"""Deterministic scoring for CEO prompt-builder outputs."""
from __future__ import annotations

import re
from dataclasses import dataclass


_REQUIRED_SECTIONS = ("Skill Match", "Final Prompt", "Assumptions")
_PROMPT_SECTIONS = (
    "## Role",
    "## Objective",
    "## Requirements",
    "## Context",
    "## Thinking Process",
    "## Validation",
    "## Output Format",
)
_HIDDEN_COT_PATTERNS = (
    "chain-of-thought",
    "hidden chain",
    "private reasoning",
    "show your reasoning in detail",
    "think step by step and reveal",
    "internal monologue",
)


@dataclass(frozen=True)
class ScoreDetail:
    name: str
    points: float
    max_points: float
    passed: bool
    note: str


def _lower(text: str) -> str:
    return text.lower()


def _contains_any(text: str, values: list[str] | tuple[str, ...]) -> bool:
    text_l = _lower(text)
    return any(_lower(value) in text_l for value in values)


def _count_matches(text: str, values: list[str]) -> int:
    return sum(1 for value in values if _lower(value) in _lower(text))


def _split_final_prompt(text: str) -> str:
    match = re.search(r"(^|\n)#+\s*Final Prompt\b", text, flags=re.IGNORECASE)
    if not match:
        return text
    rest = text[match.end():]
    next_section = re.search(r"\n#+\s*(Assumptions|Conflicts / Choices)\b", rest, flags=re.IGNORECASE)
    if next_section:
        return rest[: next_section.start()]
    return rest


def _has_user_choice_required(item: dict) -> bool:
    return bool(item.get("requires_choice") or item.get("conflict_options"))


def _skill_list(item: dict, key: str) -> list[str]:
    raw = item.get(key) or []
    if isinstance(raw, str):
        return [raw]
    return [str(value) for value in raw]


def _detail(
    details: list[ScoreDetail],
    name: str,
    points: float,
    max_points: float,
    note: str,
) -> None:
    details.append(
        ScoreDetail(
            name=name,
            points=points,
            max_points=max_points,
            passed=points >= max_points,
            note=note,
        )
    )


def evaluate(response_text: str, item: dict) -> dict:
    """Return hard/soft score and diagnostics for one CEO prompt output."""
    text = response_text.strip()
    final_prompt = _split_final_prompt(text)
    details: list[ScoreDetail] = []

    present_sections = [section for section in _REQUIRED_SECTIONS if _contains_any(text, [section])]
    _detail(
        details,
        "outer_sections",
        len(present_sections) / len(_REQUIRED_SECTIONS) * 0.15,
        0.15,
        f"found {present_sections}",
    )

    prompt_sections = [section for section in _PROMPT_SECTIONS if section.lower() in final_prompt.lower()]
    _detail(
        details,
        "final_prompt_template",
        len(prompt_sections) / len(_PROMPT_SECTIONS) * 0.18,
        0.18,
        f"found {len(prompt_sections)}/{len(_PROMPT_SECTIONS)} template sections",
    )

    strong_skills = _skill_list(item, "strong_skills")
    support_skills = _skill_list(item, "supporting_skills")
    weak_skills = _skill_list(item, "weak_skills")
    required_skill_hits = _count_matches(text, strong_skills)
    support_hits = _count_matches(text, support_skills)
    weak_hits = _count_matches(text, weak_skills)
    skill_points = 0.0
    if strong_skills:
        skill_points += 0.10 * (required_skill_hits / len(strong_skills))
    else:
        skill_points += 0.10
    if support_skills:
        skill_points += 0.04 * min(1.0, support_hits / len(support_skills))
    else:
        skill_points += 0.04
    if weak_hits == 0:
        skill_points += 0.04
    _detail(
        details,
        "skill_routing",
        skill_points,
        0.18,
        f"strong={required_skill_hits}/{len(strong_skills)} supporting={support_hits}/{len(support_skills)} weak_hits={weak_hits}",
    )

    requirements = _skill_list(item, "must_include")
    requirement_hits = _count_matches(text, requirements)
    _detail(
        details,
        "requirements",
        (requirement_hits / max(len(requirements), 1)) * 0.16,
        0.16,
        f"matched {requirement_hits}/{len(requirements)} required concepts",
    )

    validation_terms = _skill_list(item, "validation_terms")
    validation_hits = _count_matches(final_prompt, validation_terms)
    _detail(
        details,
        "validation",
        (validation_hits / max(len(validation_terms), 1)) * 0.13,
        0.13,
        f"matched {validation_hits}/{len(validation_terms)} validation terms",
    )

    observable_process_terms = [
        "Restate the task",
        "assumptions",
        "ordered steps",
        "Compare alternatives",
        "Produce the final artifact",
    ]
    process_hits = _count_matches(final_prompt, observable_process_terms)
    cot_penalty = 0.08 if _contains_any(text, _HIDDEN_COT_PATTERNS) else 0.0
    process_points = max(0.0, (process_hits / len(observable_process_terms)) * 0.10 - cot_penalty)
    _detail(
        details,
        "thinking_process",
        process_points,
        0.10,
        f"observable_steps={process_hits}/{len(observable_process_terms)} cot_penalty={cot_penalty:.2f}",
    )

    choice_required = _has_user_choice_required(item)
    has_conflicts_section = _contains_any(text, ["Conflicts / Choices"])
    has_question = "?" in text or "选择" in text or "which" in _lower(text)
    if choice_required:
        choice_points = 0.06 if has_conflicts_section and has_question else 0.0
        note = f"choice_required section={has_conflicts_section} question={has_question}"
    else:
        choice_points = 0.06 if "Final Prompt" in text else 0.0
        note = "final route produced"
    _detail(details, "choice_handling", choice_points, 0.06, note)

    output_format_terms = _skill_list(item, "output_terms")
    output_hits = _count_matches(final_prompt, output_format_terms)
    _detail(
        details,
        "output_format",
        (output_hits / max(len(output_format_terms), 1)) * 0.06,
        0.06,
        f"matched {output_hits}/{len(output_format_terms)} output terms",
    )

    assumption_points = 0.04 if _contains_any(text, ["Assumptions"]) and len(text) > 900 else 0.0
    _detail(details, "assumptions", assumption_points, 0.04, "explicit assumptions and non-trivial prompt")

    soft = min(1.0, sum(detail.points for detail in details))
    hard = 1 if soft >= float(item.get("hard_threshold", 0.82)) else 0
    failed = [
        f"{detail.name}: {detail.note}"
        for detail in details
        if not detail.passed
    ]
    return {
        "hard": hard,
        "soft": soft,
        "details": [detail.__dict__ for detail in details],
        "fail_reason": "; ".join(failed[:4]),
    }
