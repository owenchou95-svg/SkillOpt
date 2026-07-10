"""CEO prompt-builder environment adapter."""
from __future__ import annotations

import os

from skillopt.datasets.base import BatchSpec
from skillopt.envs.base import EnvAdapter
from skillopt.envs.ceo.dataloader import CEODataLoader
from skillopt.envs.ceo.rollout import run_batch
from skillopt.gradient.reflect import run_minibatch_reflect


class CEOAdapter(EnvAdapter):
    """Adapter for optimizing prompt-builder skills."""

    def __init__(
        self,
        split_dir: str = "",
        data_path: str = "",
        split_mode: str = "split_dir",
        split_ratio: str = "2:1:7",
        split_seed: int = 42,
        split_output_dir: str = "",
        max_turns: int = 1,
        exec_timeout: int = 120,
        workers: int = 4,
        analyst_workers: int = 4,
        failure_only: bool = False,
        minibatch_size: int = 4,
        edit_budget: int = 3,
        seed: int = 42,
        limit: int = 0,
        max_completion_tokens: int = 12000,
    ) -> None:
        self.max_turns = max_turns
        self.exec_timeout = exec_timeout
        self.workers = workers
        self.max_completion_tokens = int(max_completion_tokens)
        self.analyst_workers = analyst_workers
        self.failure_only = failure_only
        self.minibatch_size = minibatch_size
        self.edit_budget = edit_budget
        self.dataloader = CEODataLoader(
            split_dir=split_dir,
            data_path=data_path,
            split_mode=split_mode,
            split_ratio=split_ratio,
            split_seed=split_seed,
            split_output_dir=split_output_dir,
            seed=seed,
            limit=limit,
        )

    def setup(self, cfg: dict) -> None:
        super().setup(cfg)
        self.dataloader.setup(cfg)

    def get_dataloader(self):
        return self.dataloader

    def build_env_from_batch(self, batch: BatchSpec, **kwargs):
        return list(batch.payload or [])

    def build_train_env(self, batch_size: int, seed: int, **kwargs):
        batch = self.dataloader.build_train_batch(batch_size=batch_size, seed=seed, **kwargs)
        return self.build_env_from_batch(batch, **kwargs)

    def build_eval_env(self, env_num: int, split: str, seed: int, **kwargs):
        batch = self.dataloader.build_eval_batch(env_num=env_num, split=split, seed=seed, **kwargs)
        return self.build_env_from_batch(batch, **kwargs)

    def rollout(self, env_manager, skill_content: str, out_dir: str, **kwargs) -> list[dict]:
        items: list[dict] = env_manager
        return run_batch(
            items=items,
            out_root=out_dir,
            skill_content=skill_content,
            max_turns=self.max_turns,
            exec_timeout=self.exec_timeout,
            workers=self.workers,
            max_completion_tokens=self.max_completion_tokens,
            diagnostic_mode=kwargs.get("diagnostic_mode", False),
            diagnostic_instruction=kwargs.get("diagnostic_instruction", ""),
            task_timeout=self.exec_timeout,
        )

    def reflect(self, results: list[dict], skill_content: str, out_dir: str, **kwargs) -> list[dict | None]:
        prediction_dir = kwargs.get("prediction_dir", os.path.join(out_dir, "predictions"))
        patches_dir = kwargs.get("patches_dir", os.path.join(out_dir, "patches"))
        random_seed = kwargs.get("random_seed")
        step_buffer_context = kwargs.get("step_buffer_context", "")
        meta_skill_context = kwargs.get("meta_skill_context", "")
        patches = run_minibatch_reflect(
            results=results,
            skill_content=skill_content,
            prediction_dir=prediction_dir,
            patches_dir=patches_dir,
            workers=self.analyst_workers,
            failure_only=self.failure_only,
            minibatch_size=self.minibatch_size,
            edit_budget=self.edit_budget,
            random_seed=random_seed,
            error_system=self.get_error_minibatch_prompt(),
            success_system=self.get_success_minibatch_prompt(),
            step_buffer_context=step_buffer_context,
            meta_skill_context=meta_skill_context,
            update_mode=getattr(self, "_cfg", {}).get("skill_update_mode", "patch"),
        )
        patches = [patch for patch in patches if _patch_preserves_ceo_contract(patch)]
        fallback = _build_fallback_patch(results, skill_content)
        if fallback is None:
            return patches
        if any(isinstance(patch, dict) and patch.get("patch") for patch in patches):
            patches.append(fallback)
            return patches
        os.makedirs(patches_dir, exist_ok=True)
        with open(os.path.join(patches_dir, "fallback_patch.json"), "w", encoding="utf-8") as f:
            import json

            json.dump(fallback, f, ensure_ascii=False, indent=2)
        return [fallback]

    def get_task_types(self) -> list[str]:
        return [
            "prompt_builder",
            "skill_routing",
            "conflict_resolution",
            "clarification_required",
            "goal_mode_incomplete",
            "goal_mode_complete",
            "goal_mode_routed",
        ]


def _build_fallback_patch(results: list[dict], skill_content: str) -> dict | None:
    failed = [row for row in results if float(row.get("hard", 0) or 0) < 1.0]
    if not failed:
        return None

    reasons = " ".join(str(row.get("fail_reason", "")) for row in failed)
    skill_lower = skill_content.lower()
    edits: list[dict] = []

    if (
        ("final_prompt_template" in reasons or "error:" in reasons or "timeout" in reasons)
        and "## final prompt template" not in skill_lower
    ):
        edits.append(
            {
                "op": "append",
                "content": (
                    "\n## Final Prompt Template Discipline\n\n"
                    "Inside `Final Prompt`, always emit the explicit headings `## Role`, "
                    "`## Objective`, `## Requirements`, `## Context`, `## Thinking Process`, "
                    "`## Validation`, and `## Output Format`. Do not replace these headings "
                    "with informal labels like Requirements, Execution workflow, or Completion report.\n"
                ),
            }
        )

    if "weak_hits=" in reasons and "## skill exclusion discipline" not in skill_lower:
        edits.append(
            {
                "op": "append",
                "content": (
                    "\n## Skill Exclusion Discipline\n\n"
                    "When listing weak matches, explicitly mark them as excluded and do not include "
                    "their `$skill-name` invocations in the `Final Prompt` skill list unless the user "
                    "asked for alternatives. The executable prompt should invoke only strong matches "
                    "and truly useful supporting matches.\n"
                ),
            }
        )

    if "observable_steps=" in reasons and "## observable thinking process" not in skill_lower:
        edits.append(
            {
                "op": "append",
                "content": (
                    "\n## Observable Thinking Process\n\n"
                    "The `## Thinking Process` section in the generated prompt must use observable "
                    "instructions such as: restate the task in concrete terms, identify assumptions, "
                    "break work into ordered steps, compare alternatives when they materially affect "
                    "the outcome, and produce the final artifact. Never ask the agent to reveal hidden "
                    "chain-of-thought.\n"
                ),
            }
        )

    if "validation:" in reasons and "## validation specificity" not in skill_lower:
        edits.append(
            {
                "op": "append",
                "content": (
                    "\n## Validation Specificity\n\n"
                    "Tie validation to the selected skills and deliverable. Name the concrete commands, "
                    "checks, screenshots, file renders, CI statuses, or artifact inspections that would "
                    "prove the prompt was executed successfully.\n"
                ),
            }
        )

    if "clarification_path:" in reasons and "## demand triage" not in skill_lower:
        edits.append(
            {
                "op": "append",
                "content": (
                    "\n## Demand Triage\n\n"
                    "Before writing the executable prompt, classify the request as `Direct Path` "
                    "or `Clarification Path`. Use `Clarification Path` when the request is missing "
                    "two or more of goal, deliverable, success criteria, or scope boundary; when the "
                    "user says not to assume; or when the request needs shaping before execution. "
                    "For `Clarification Path`, route strongly to `$office-hours` CEO Handoff Mode, "
                    "ask it to produce a `## Clarified Spec` with goal, deliverables, in-scope and "
                    "out-of-scope boundaries, decision boundaries, constraints, acceptance criteria, "
                    "risks and reversibility, open questions, and CEO handoff summary, then instruct "
                    "the user or downstream agent to return the clarified spec to `$ceo` for the final "
                    "execution prompt. Do not invent the final implementation prompt.\n"
                ),
            }
        )

    if not edits:
        return None

    return {
        "batch_size": len(failed),
        "failure_summary": [
            {
                "failure_type": "deterministic_ceo_quality_checks",
                "count": len(failed),
                "description": reasons[:500],
            }
        ],
        "patch": {
            "reasoning": "Fallback patch generated from deterministic CEO evaluator failure categories.",
            "edits": edits[:3],
        },
        "source_type": "failure",
    }


def _patch_preserves_ceo_contract(patch: dict | None) -> bool:
    if not isinstance(patch, dict):
        return False
    payload = patch.get("patch", patch)
    if not isinstance(payload, dict):
        return False
    for edit in payload.get("edits", []) or []:
        if not isinstance(edit, dict):
            continue
        text = "\n".join(
            str(edit.get(key, ""))
            for key in ("target", "content")
            if edit.get(key)
        ).lower()
        if "final prompt" not in text:
            continue
        invented_skeleton = any(
            marker in text
            for marker in (
                "# task",
                "# skill routing",
                "# observable workflow",
                "mandatory final prompt skeleton",
            )
        )
        ceo_template = all(
            heading in text
            for heading in (
                "## role",
                "## objective",
                "## requirements",
                "## context",
                "## thinking process",
                "## validation",
                "## output format",
            )
        )
        if invented_skeleton and not ceo_template:
            return False
    return True
