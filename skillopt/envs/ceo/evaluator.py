"""Deterministic scoring for CEO prompt-builder outputs."""
from __future__ import annotations

import re
from dataclasses import dataclass


_REQUIRED_SECTIONS = ("Skill Match", "Final Prompt", "Assumptions")
_CONTRACT_SECTIONS = (
    "Triage",
    "Skill Inventory Report",
    "Skill Match",
    "Contract Check",
    "Final Prompt",
    "Assumptions",
)
_PROMPT_SECTIONS = (
    "## Role",
    "## Objective",
    "## Requirements",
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
_DEFAULT_CLARIFICATION_TERMS = (
    "$office-hours",
    "Clarified Spec",
    "Goal",
    "Deliverables",
    "In Scope",
    "Out of Scope / Non-goals",
    "clarify",
    "requirements",
    "acceptance criteria",
    "non-goals",
    "decision boundaries",
    "$ceo",
)
_NEGATION_TERMS = (
    "do not",
    "don't",
    "not yet",
    "instead of",
    "rather than",
    "not ",
    "never",
    "without",
    "不要",
    "不得",
    "禁止",
    "不包含",
    "不要求",
    "无需",
    "不应",
    "不会",
    "无需",
)
_EXCLUSION_TERMS = (
    "excluded",
    "exclude",
    "not needed",
    "not relevant",
    "not necessary",
    "do not use",
    "out of scope",
    "later",
    "optional",
    "不选",
    "排除",
    "不需要",
    "无关",
    "范围外",
    "不要使用",
    "不得使用",
    "不使用",
    "不要调用",
    "不调用",
    "以后",
    "后续",
    "仅当",
)
_ACTIVE_SKILL_TERMS = (
    "use",
    "invoke",
    "route",
    "run",
    "primary",
    "supporting",
    "strong",
    "selected",
    "选用",
    "使用",
    "调用",
    "路由",
    "强匹配",
    "支持",
    "主",
)
_OBSERVABLE_WORK_TERMS = (
    "inspect",
    "identify",
    "compare",
    "implement",
    "verify",
    "report",
    "produce",
    "review",
    "run",
    "check",
    "read",
    "reproduce",
    "定位",
    "检查",
    "识别",
    "比较",
    "实现",
    "验证",
    "报告",
    "产出",
    "复现",
    "读取",
    "收集",
    "选择",
    "判断",
    "明确",
    "输出",
)
_VALIDATION_EVIDENCE_TERMS = (
    "verify",
    "check",
    "test",
    "run",
    "open",
    "render",
    "screenshot",
    "logs",
    "status",
    "evidence",
    "artifact",
    "file",
    "command",
    "确认",
    "检查",
    "测试",
    "运行",
    "打开",
    "渲染",
    "截图",
    "日志",
    "状态",
    "证据",
    "产物",
    "文件",
    "命令",
)
_SKILL_INVOCATION_RE = re.compile(r"\$([A-Za-z0-9][A-Za-z0-9:_-]*)")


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


def _section_text(text: str, section: str) -> str:
    pattern = re.compile(rf"(^|\n)#+\s*{re.escape(section)}\b[^\n]*\n?", flags=re.IGNORECASE)
    match = pattern.search(text)
    if not match:
        return ""
    rest = text[match.end():]
    next_section = re.search(r"\n#+\s+\S", rest)
    if next_section:
        return rest[: next_section.start()]
    return rest


def _required_sections_for_response(text: str) -> tuple[str, ...]:
    if _contains_any(text, ["Goal Ready"]):
        return ("Goal Ready", "Skill", "Final Prompt")
    if _contains_any(text, ["Route"]) and _contains_any(text, ["Skill"]):
        return ("Route", "Skill", "Final Prompt")
    if _contains_any(text, ["Route"]) and _contains_any(text, ["Final Prompt"]):
        return ("Route", "Final Prompt")
    return _CONTRACT_SECTIONS


def _compact_untraceable_skills(text: str) -> list[str]:
    if not _contains_any(text, ["Route", "Goal Ready"]) or not _contains_any(text, ["Skill"]):
        return []
    skill_section = _section_text(text, "Skill")
    selected: set[str] = set()
    candidates: set[str] = set()
    for line in skill_section.splitlines():
        if re.search(r"selected\s*[:：]|选择\s*[:：]", line, re.IGNORECASE):
            selected.update(_SKILL_INVOCATION_RE.findall(line))
        if re.search(r"candidates?\s*[:=]|候选\s*[:：=]", line, re.IGNORECASE):
            candidates.update(_SKILL_INVOCATION_RE.findall(line))
    return sorted(selected - candidates)


def _has_user_choice_required(item: dict) -> bool:
    return bool(item.get("requires_choice") or item.get("conflict_options"))


def _has_clarification_required(item: dict) -> bool:
    return bool(item.get("clarification_required") or item.get("task_type") == "clarification_required")


def _skill_list(item: dict, key: str) -> list[str]:
    raw = item.get(key) or []
    if isinstance(raw, str):
        return [raw]
    return [str(value) for value in raw]


def _missing_skills(text: str, values: list[str]) -> list[str]:
    text_l = _lower(text)
    return [value for value in values if _lower(value) not in text_l]


def _has_unnegated_phrase(text: str, phrase: str) -> bool:
    text_l = _lower(text)
    phrase_l = _lower(phrase)
    start = 0
    while True:
        idx = text_l.find(phrase_l, start)
        if idx < 0:
            return False
        prefix = text_l[max(0, idx - 32):idx]
        if not any(term in prefix for term in _NEGATION_TERMS):
            return True
        start = idx + len(phrase_l)


def _count_unnegated_matches(text: str, values: list[str]) -> int:
    return sum(1 for value in values if _has_unnegated_phrase(text, value))


def _has_forbidden_cot_request(text: str) -> bool:
    for line in text.splitlines():
        line_l = _lower(line)
        if not any(pattern in line_l for pattern in _HIDDEN_COT_PATTERNS):
            continue
        if any(term in line_l for term in _NEGATION_TERMS):
            continue
        return True
    return False


def _count_active_weak_skill_hits(text: str, values: list[str]) -> int:
    hits = 0
    for value in values:
        value_l = _lower(value)
        active = False
        for line in text.splitlines():
            line_l = _lower(line)
            if value_l not in line_l:
                continue
            if "|" in line_l:
                continue
            if "penalized" in line_l or "not selected" in line_l:
                continue
            if any(term in line_l for term in _EXCLUSION_TERMS):
                continue
            if any(term in line_l for term in _ACTIVE_SKILL_TERMS):
                active = True
                break
        if active:
            hits += 1
    return hits


def _structured_output_score(section: str) -> float:
    if not section.strip():
        return 0.0
    bullet_count = len(re.findall(r"(?m)^\s*(?:[-*]|\d+[.)])\s+", section))
    field_count = len(re.findall(r"(?m)^\s*[-*]?\s*`?[^:\n`]{2,40}`?\s*[:：]", section))
    has_code_block = "```" in section
    score = 0.0
    if bullet_count >= 3 or field_count >= 3:
        score += 0.7
    elif bullet_count >= 1 or field_count >= 1:
        score += 0.35
    if has_code_block:
        score += 0.3
    return min(1.0, score)


def _observable_process_score(section: str) -> tuple[float, int, int, bool]:
    if not section.strip():
        return 0.0, 0, 0, False
    step_count = len(re.findall(r"(?m)^\s*(?:[-*]|\d+[.)])\s+", section))
    term_hits = _count_matches(section, list(_OBSERVABLE_WORK_TERMS))
    forbidden_cot = _has_forbidden_cot_request(section)
    if forbidden_cot:
        return 0.0, step_count, term_hits, True
    score = 0.0
    if step_count >= 4:
        score += 0.65
    elif step_count >= 2:
        score += 0.35
    score += 0.35 * min(1.0, term_hits / 4)
    return min(1.0, score), step_count, term_hits, False


def _validation_score(section: str, terms: list[str]) -> tuple[float, int, int]:
    term_hits = _count_matches(section, terms)
    evidence_hits = _count_matches(section, list(_VALIDATION_EVIDENCE_TERMS))
    term_score = term_hits / max(len(terms), 1)
    evidence_score = min(1.0, evidence_hits / 5)
    return max(term_score, evidence_score), term_hits, evidence_hits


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
    if _contains_any(text, ["Goal Check"]) and _contains_any(text, ["Status: Incomplete"]):
        question_section = _section_text(text, "Question")
        question_count = question_section.count("?") + question_section.count("？")
        passed = (
            item.get("task_type") == "goal_mode_incomplete"
            and bool(question_section.strip())
            and question_count == 1
            and "Final Prompt" not in text
            and len(text.splitlines()) <= 15
        )
        return {
            "hard": 1 if passed else 0,
            "soft": 1.0 if passed else 0.0,
            "details": [
                ScoreDetail(
                    name="goal_incomplete_contract",
                    points=1.0 if passed else 0.0,
                    max_points=1.0,
                    passed=passed,
                    note=f"question_count={question_count} lines={len(text.splitlines())}",
                ).__dict__
            ],
            "fail_reason": "" if passed else "goal_incomplete_contract: expected <=15 lines, one question, and no Final Prompt",
        }
    final_prompt = _split_final_prompt(text)
    details: list[ScoreDetail] = []
    clarification_required = _has_clarification_required(item)
    clarification_gate_failed = False
    cot_gate_failed = _has_forbidden_cot_request(text)
    exact_skill_gate_failed = False
    untraceable_skills = _compact_untraceable_skills(text)
    provenance_gate_failed = bool(untraceable_skills)

    required_sections = _required_sections_for_response(text)
    present_sections = [section for section in required_sections if _contains_any(text, [section])]
    contract_gate_failed = len(present_sections) < len(required_sections)
    _detail(
        details,
        "outer_sections",
        len(present_sections) / len(required_sections) * 0.15,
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
    weak_hits = _count_active_weak_skill_hits(final_prompt, weak_skills)
    missing_strong_skills = _missing_skills(text, strong_skills)
    exact_skill_gate_failed = bool(missing_strong_skills)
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
    validation_section = _section_text(final_prompt, "Validation") or final_prompt
    validation_fraction, validation_hits, validation_evidence_hits = _validation_score(validation_section, validation_terms)
    _detail(
        details,
        "validation",
        validation_fraction * 0.13,
        0.13,
        f"matched {validation_hits}/{len(validation_terms)} validation terms; evidence={validation_evidence_hits}",
    )

    process_section = _section_text(final_prompt, "Thinking Process")
    process_fraction, process_steps, process_hits, forbidden_cot = _observable_process_score(process_section)
    if not process_section.strip():
        process_fraction = 1.0
    _detail(
        details,
        "thinking_process",
        process_fraction * 0.10,
        0.10,
        f"observable_steps={process_steps} observable_terms={process_hits} forbidden_cot={forbidden_cot}",
    )

    choice_required = _has_user_choice_required(item)
    has_conflicts_section = _contains_any(text, ["Conflicts / Choices"])
    has_question = "?" in text or "选择" in text or "which" in _lower(text)
    if clarification_required:
        choice_points = 0.06 if "Final Prompt" in text else 0.0
        note = "clarification route produced"
    elif choice_required:
        choice_points = 0.06 if has_conflicts_section and has_question else 0.0
        note = f"choice_required section={has_conflicts_section} question={has_question}"
    else:
        choice_points = 0.06 if "Final Prompt" in text else 0.0
        note = "final route produced"
    _detail(details, "choice_handling", choice_points, 0.06, note)

    output_format_terms = _skill_list(item, "output_terms")
    output_section = _section_text(final_prompt, "Output Format") or final_prompt
    output_hits = _count_matches(output_section, output_format_terms)
    output_fraction = max(
        output_hits / max(len(output_format_terms), 1),
        _structured_output_score(output_section),
    )
    _detail(
        details,
        "output_format",
        output_fraction * 0.06,
        0.06,
        f"matched {output_hits}/{len(output_format_terms)} output terms",
    )

    requirements_section = _section_text(final_prompt, "Requirements")
    has_boundaries = _contains_any(
        requirements_section,
        ["assumption", "boundary", "risk", "reversibility", "假设", "边界", "风险", "可逆"],
    )
    assumption_points = 0.04 if has_boundaries or (_contains_any(text, ["Assumptions"]) and len(text) > 900) else 0.0
    _detail(details, "assumptions", assumption_points, 0.04, "assumptions encoded as execution boundaries")

    if clarification_required:
        clarification_terms = _skill_list(item, "clarification_terms") or list(_DEFAULT_CLARIFICATION_TERMS)
        clarification_hits = _count_matches(text, clarification_terms)
        forbidden_terms = _skill_list(item, "forbidden_direct_terms")
        forbidden_hits = _count_unnegated_matches(final_prompt, forbidden_terms)
        has_office_hours_handoff = "$office-hours" in text
        has_clarified_spec = "Clarified Spec" in text
        has_return_to_ceo = _contains_any(text, ["$ceo", "return to ceo", "back to ceo", "回到 $ceo"])
        clarification_points = 0.0
        if has_office_hours_handoff and has_clarified_spec:
            clarification_points += 0.04
        clarification_points += 0.04 * min(1.0, clarification_hits / max(len(clarification_terms), 1))
        if has_return_to_ceo and forbidden_hits == 0:
            clarification_points += 0.02
        clarification_gate_failed = (
            not has_office_hours_handoff
            or not has_clarified_spec
            or not has_return_to_ceo
            or clarification_hits < max(4, len(clarification_terms) // 2)
            or forbidden_hits > 0
        )
        _detail(
            details,
            "clarification_path",
            clarification_points,
            0.10,
            (
                f"terms={clarification_hits}/{len(clarification_terms)} "
                f"office_hours={has_office_hours_handoff} clarified_spec={has_clarified_spec} "
                f"return_to_ceo={has_return_to_ceo} "
                f"forbidden_unnegated={forbidden_hits}"
            ),
        )

    soft = min(1.0, sum(detail.points for detail in details))
    hard = (
        1
        if soft >= float(item.get("hard_threshold", 0.82))
        and not clarification_gate_failed
        and not contract_gate_failed
        and not cot_gate_failed
        and not exact_skill_gate_failed
        and not provenance_gate_failed
        else 0
    )
    failed = [
        f"{detail.name}: {detail.note}"
        for detail in details
        if not detail.passed
    ]
    if contract_gate_failed:
        failed.insert(0, "outer_sections: missing required CEO contract sections")
    if cot_gate_failed:
        failed.insert(0, "thinking_process: forbidden hidden chain-of-thought request")
    if exact_skill_gate_failed:
        failed.insert(0, f"skill_routing: missing exact strong skill invocation(s): {', '.join(missing_strong_skills)}")
    if provenance_gate_failed:
        failed.insert(0, f"skill_provenance: selected skill(s) not in candidates: {', '.join(untraceable_skills)}")
    if clarification_gate_failed:
        failed.insert(0, "clarification_path: required $office-hours Clarified Spec handoff with return to $ceo")
    return {
        "hard": hard,
        "soft": soft,
        "details": [detail.__dict__ for detail in details],
        "fail_reason": "; ".join(failed[:4]),
    }
