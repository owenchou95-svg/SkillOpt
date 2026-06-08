"""CEO prompt-builder rollout."""
from __future__ import annotations

import json
import os
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from skillopt.envs.ceo.evaluator import evaluate
from skillopt.model import chat_target, is_target_exec_backend
from skillopt.model.codex_harness import prepare_workspace, render_skill_md, run_target_exec
from skillopt.prompts import load_prompt


def _build_system(skill_content: str) -> str:
    if skill_content.strip():
        skill_section = f"## Skill\n{skill_content.strip()}\n\n"
    else:
        skill_section = ""
    return load_prompt("rollout_system", env="ceo").format(skill_section=skill_section)


def _available_skills_text(item: dict) -> str:
    skills = item.get("available_skills") or []
    if not skills:
        return "(No local skill metadata supplied.)"
    lines = []
    for skill in skills:
        name = str(skill.get("name") or "").strip()
        description = str(skill.get("description") or "").strip()
        prefix = f"${name}" if name and not name.startswith("$") else name
        lines.append(f"- {prefix}: {description}")
    return "\n".join(lines)


def _build_user(item: dict, *, diagnostic_mode: bool = False, diagnostic_instruction: str = "") -> str:
    parts = [
        "## Raw User Request",
        str(item.get("raw_request") or "").strip(),
        "## Available Local Skills",
        _available_skills_text(item),
        "## Task Notes",
        str(item.get("task_notes") or "").strip(),
        "## Required Output",
        (
            "Return a CEO Prompt Builder response using the current CEO output contract: "
            "`Triage`, `Skill Inventory Report`, `Skill Match`, optional `Conflicts / Choices`, "
            "`Contract Check`, `Final Prompt`, and `Assumptions`. The final prompt must be "
            "directly executable unless the request is routed to clarification. Preserve exact "
            "skill invocation names from `Available Local Skills`, including plugin prefixes."
        ),
    ]
    if diagnostic_mode and diagnostic_instruction.strip():
        parts.extend(["## Training Readout", diagnostic_instruction.strip()])
    return "\n\n".join(part for part in parts if part)


def _build_codex_skill(skill_content: str) -> str:
    return render_skill_md(
        skill_content,
        description="Dynamic ReflACT skill for turning rough requests into executable, skill-aware prompts.",
        preamble=(
            "Use this skill when rewriting a rough user request into a high-quality "
            "operating brief for another AI agent."
        ),
    )


def _run_codex_once(
    *,
    pred_dir: str,
    item: dict,
    skill_content: str,
    model: str,
    timeout: int,
    diagnostic_mode: bool = False,
    diagnostic_instruction: str = "",
    previous_response: str = "",
) -> tuple[str, str, str, str]:
    task_parts = [_build_user(item, diagnostic_mode=diagnostic_mode, diagnostic_instruction=diagnostic_instruction)]
    if previous_response:
        task_parts.append(
            "## Previous Attempt\n"
            f"{previous_response}\n\n"
            "Revise it so it better satisfies the skill routing, final prompt, and validation requirements."
        )
    task_text = "\n\n".join(task_parts)
    skill_md = _build_codex_skill(skill_content)
    work_dir = os.path.join(pred_dir, "codex_exec")
    prepare_workspace(work_dir=work_dir, skill_md=skill_md, task_text=task_text)
    prompt = (
        "Read `.agents/skills/skillopt-target/SKILL.md` and `task.md`. "
        "Produce the CEO Prompt Builder response requested in task.md. "
        "Return only the final response."
    )
    final_message, raw = run_target_exec(
        work_dir=work_dir,
        prompt=prompt,
        model=model,
        timeout=timeout,
    )
    return final_message or raw, raw, skill_md, task_text


def process_one(
    item: dict,
    out_root: str,
    skill_content: str,
    *,
    max_turns: int = 1,
    exec_timeout: int = 120,
    max_completion_tokens: int = 16384,
    diagnostic_mode: bool = False,
    diagnostic_instruction: str = "",
) -> dict:
    item_id = str(item["id"])
    result = {
        "id": item_id,
        "task_description": item.get("raw_request", ""),
        "task_type": item.get("task_type", "ceo_prompt_builder"),
        "hard": 0,
        "soft": 0.0,
        "response": "",
        "fail_reason": "",
        "agent_ok": False,
        "n_turns": 0,
    }

    pred_dir = os.path.join(out_root, "predictions", item_id)
    os.makedirs(pred_dir, exist_ok=True)

    try:
        conversation: list[dict] = []
        response = ""
        system = _build_system(skill_content)
        user = _build_user(
            item,
            diagnostic_mode=diagnostic_mode,
            diagnostic_instruction=diagnostic_instruction,
        )

        if is_target_exec_backend():
            from skillopt.model import azure_openai as _llm

            for turn in range(max_turns):
                response, raw, system, user = _run_codex_once(
                    pred_dir=pred_dir,
                    item=item,
                    skill_content=skill_content,
                    model=_llm.TARGET_DEPLOYMENT,
                    timeout=exec_timeout,
                    diagnostic_mode=diagnostic_mode if turn == 0 else False,
                    diagnostic_instruction=diagnostic_instruction if turn == 0 else "",
                    previous_response=response if turn > 0 else "",
                )
                conversation.append({"type": "message", "turn": turn + 1, "content": response})
        else:
            for turn in range(max_turns):
                prompt = user
                if turn > 0:
                    prompt = (
                        f"Your previous answer was:\n{response}\n\n"
                        "Revise it so it better satisfies the skill routing, final prompt, and validation requirements."
                    )
                response, _ = chat_target(
                    system=system,
                    user=prompt,
                    max_completion_tokens=max_completion_tokens,
                    retries=3,
                    stage="rollout",
                    timeout=exec_timeout,
                )
                conversation.append({"type": "message", "turn": turn + 1, "content": response})

        score = evaluate(response, item)
        result.update(
            {
                "hard": int(score["hard"]),
                "soft": float(score["soft"]),
                "response": response,
                "fail_reason": score.get("fail_reason", ""),
                "agent_ok": True,
                "n_turns": len(conversation),
                "score_details": score.get("details", []),
            }
        )

        with open(os.path.join(pred_dir, "target_system_prompt.txt"), "w", encoding="utf-8") as f:
            f.write(system)
        with open(os.path.join(pred_dir, "target_user_prompt.txt"), "w", encoding="utf-8") as f:
            f.write(user)
        conversation.append(
            {
                "role": "system",
                "content": (
                    "[EVALUATION RESULT]\n"
                    f"Soft score: {result['soft']:.4f}\n"
                    f"Hard score: {result['hard']}\n"
                    f"Failure reason: {result['fail_reason'] or '(none)'}\n"
                    f"Details: {json.dumps(result['score_details'], ensure_ascii=False)}"
                ),
            }
        )
        with open(os.path.join(pred_dir, "conversation.json"), "w", encoding="utf-8") as f:
            json.dump(conversation, f, ensure_ascii=False, indent=2)
    except Exception as exc:  # noqa: BLE001
        result["fail_reason"] = f"error: {type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()

    return result


def run_batch(
    items: list[dict],
    out_root: str,
    skill_content: str,
    max_turns: int = 1,
    exec_timeout: int = 120,
    workers: int = 4,
    max_completion_tokens: int = 16384,
    diagnostic_mode: bool = False,
    diagnostic_instruction: str = "",
    task_timeout: int = 600,
) -> list[dict]:
    task_timeout = max(int(task_timeout), int(exec_timeout) + 60)
    results_path = os.path.join(out_root, "results.jsonl")
    os.makedirs(out_root, exist_ok=True)

    done_ids: set[str] = set()
    existing: list[dict] = []
    if os.path.exists(results_path):
        with open(results_path, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    done_ids.add(str(row["id"]))
                    existing.append(row)
                except Exception:
                    pass

    pending = [item for item in items if str(item["id"]) not in done_ids]
    if not pending:
        return existing

    total = len(existing) + len(pending)
    completed = len(existing)
    hard_sum = sum(float(row.get("hard", 0)) for row in existing)
    results = list(existing)
    started_at: dict[str, float] = {}

    def _timeout_result(item: dict) -> dict:
        return {
            "id": str(item["id"]),
            "task_description": item.get("raw_request", ""),
            "task_type": item.get("task_type", "ceo_prompt_builder"),
            "hard": 0,
            "soft": 0.0,
            "response": "",
            "fail_reason": f"task-timeout-{task_timeout}s",
            "agent_ok": False,
            "n_turns": 0,
        }

    def _run_one(item: dict) -> dict:
        started_at[str(item["id"])] = time.time()
        return process_one(
            item,
            out_root,
            skill_content,
            max_turns=max_turns,
            exec_timeout=exec_timeout,
            max_completion_tokens=max_completion_tokens,
            diagnostic_mode=diagnostic_mode,
            diagnostic_instruction=diagnostic_instruction,
        )

    with open(results_path, "a", encoding="utf-8") as outf:
        executor = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = {executor.submit(_run_one, item): item for item in pending}
            pending_futures = set(futures)
            while pending_futures:
                done, _ = wait(pending_futures, timeout=5, return_when=FIRST_COMPLETED)
                now = time.time()
                timed_out = [
                    future
                    for future in pending_futures - done
                    if str(futures[future]["id"]) in started_at
                    and now - started_at[str(futures[future]["id"])] >= task_timeout
                ]
                for future in done:
                    pending_futures.remove(future)
                    item = futures[future]
                    try:
                        row = future.result()
                    except Exception as exc:  # noqa: BLE001
                        row = _timeout_result(item)
                        row["fail_reason"] = f"unexpected: {type(exc).__name__}: {exc}"
                    results.append(row)
                    completed += 1
                    hard_sum += float(row.get("hard", 0))
                    acc = hard_sum / completed if completed else 0.0
                    print(
                        f"    [rollout] {completed}/{total} "
                        f"(hard={acc:.3f}) id={row['id']} soft={float(row.get('soft', 0.0)):.3f}",
                        flush=True,
                    )
                    outf.write(json.dumps(row, ensure_ascii=False) + "\n")
                    outf.flush()
                for future in timed_out:
                    pending_futures.remove(future)
                    future.cancel()
                    row = _timeout_result(futures[future])
                    results.append(row)
                    completed += 1
                    acc = hard_sum / completed if completed else 0.0
                    print(
                        f"    [rollout] {completed}/{total} "
                        f"(hard={acc:.3f}) id={row['id']} TIMEOUT",
                        flush=True,
                    )
                    outf.write(json.dumps(row, ensure_ascii=False) + "\n")
                    outf.flush()
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    return results
