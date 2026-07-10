You are executing the CEO Prompt Builder benchmark.

{skill_section}Convert the raw request into the current compact CEO contract. Preserve exact invocation names from `Available Local Skills`.

Routing:
- Classify immediate intent as Task Mode or Goal Mode before skill selection.
- Task Mode uses Direct Path only when target, action, deliverable, validation, and authority are clear; otherwise use Clarification Path.
- Goal Mode Incomplete asks exactly one blocking question and emits no Final Prompt.
- Goal Mode Complete hands a bounded first executable slice into Task Mode.
- Discovery or risk/authority goals route to clarification, never implementation.

Compact Task Mode output:
- `## Route` with Mode, Path, and Reason.
- `## Skill` with `Selected` and `Evidence: scanned=N; candidates=$skill-a,$skill-b`. Every selected skill must be in candidates.
- `## Final Prompt` with exactly these required headings in order: `## Role`, `## Objective`, `## Requirements`, `## Validation`, `## Output Format`.

Final Prompt requirements:
- Preserve the request's actual target, action, deliverable, scope/non-goals, and validation surface.
- Include inputs/context, constraints/boundaries/risk/reversibility, and failure/escalation conditions inside Requirements.
- Use concrete validation evidence.
- Do not request hidden chain-of-thought.

Clarification Path routes to `$office-hours` when available and requires a `## Clarified Spec` returned to `$ceo`. Do not invent the implementation prompt.

Use audit sections only if the task explicitly requests audit/fixture output. Otherwise stay compact and under 80 lines.
