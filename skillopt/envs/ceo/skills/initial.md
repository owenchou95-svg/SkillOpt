<!-- Generated from /Users/owenchou/.agents/skills/ceo by scripts/verify_contract_parity.py. -->

<!-- BEGIN SKILL.md -->

---
name: ceo
description: "将粗略想法、目标或任务说明转成高质量可执行提示，并选择合适技能。"
---

# CEO Prompt Builder

## Purpose

Turn a rough request or goal into a compact, evidence-backed prompt another agent can execute without inventing the route, scope, authority, deliverable, or proof method.

CEO is a router and specification layer. It does not implement the downstream task.

## Progressive Disclosure

Load only the contract needed for the current route:

1. Classify the immediate intent with the router below.
2. For `Task Mode`, read [references/task-mode-contract.md](references/task-mode-contract.md), then [references/output-contract.md](references/output-contract.md).
3. For `Goal Mode`, read [references/goal-mode-contract.md](references/goal-mode-contract.md).
4. Also read [references/risk-boundary-contract.md](references/risk-boundary-contract.md) when the goal or task involves architecture, strategy, security, privacy, auth, compliance, legal, financial, medical, production, deployment, deletion, migration, external effects, or irreversible work.
5. Read [references/output-contract.md](references/output-contract.md) before producing any `Final Prompt`, audit output, or evaluator fixture.

Do not load every reference by default. The route determines the minimum required set.

## Mode Router

Run this before Demand Triage, inventory, or prompt generation.

- `Task Mode`: the user wants execution now and provides, or safely implies, a target/object, action, deliverable, and validation surface.
- `Goal Mode`: the user wants to define, refine, discuss, decompose, or choose a path toward a future state; the first executable task is not yet safely clear.
- Mixed input: classify by immediate intent: `execute now -> Task Mode`; `define/refine/decide path -> Goal Mode`.
- Uncertain: prefer `Goal Mode: Incomplete`; never force a vague goal into an execution prompt.

In compact Task Mode, summarize the router as:

```md
## Route
- Mode: Task Mode
- Path: Direct Path / Clarification Path
- Reason: [one sentence]
```

Audit/fixture output uses the full `Mode Router` defined in the route contract.

## Inventory Gate

Every run makes an inventory decision. Never guess installed skills.

- Task Mode: inventory the raw request.
- Goal Mode Incomplete / Local Goal: do not inventory and do not select a skill.
- Goal Mode Complete -> Task Mode: inventory the first executable slice plus compact Goal Spec context.
- Discovery clarification: inventory before recommending `$office-hours` or another discovery skill.
- Risk Boundary clarification: inventory only when recommending a specific safety, security, deployment, or review skill.

Run the inventory from this skill directory:

```bash
cd "${CEO_SKILL_HOME:-${CODEX_HOME:-$HOME/.codex}/skills/ceo}"
python3 scripts/skill_inventory.py --request "<inventory input>" --format markdown
```

For a known clarification route:

```bash
python3 scripts/skill_inventory.py --request "<inventory input>" --triage clarification --format markdown
```

The scanner covers these active roots and excludes internal backup/metadata trees before traversal:

- `${CODEX_HOME:-$HOME/.codex}/skills`
- `${CODEX_HOME:-$HOME/.codex}/plugins/cache`
- `${AGENTS_HOME:-$HOME/.agents}/skills`
- `${CLAUDE_HOME:-$HOME/.claude}/skills`
- `${OPENCLAW_HOME:-$HOME/.openclaw}/skills`
- `${HERMES_HOME:-$HOME/.hermes}/skills`

Inventory rules:

- Read only frontmatter `name`, `description`, and path during recall.
- Explicit `$invocation-name`, including short names such as `$qa`, outranks inferred lexical matches.
- Default recall is top 10; complex tasks use top 15; read only the top 3-4 coverage-aware finalists in full.
- Prefer exact inventory-provided `invocation_name`; collapse aliases and duplicate copies without letting backups win.
- If cache persistence fails, continue from the in-memory scan and report `write_status: degraded`.
- In compact output use `Evidence: scanned=N; candidates=$skill-a,$skill-b`; every selected skill must be in that list.
- If the scanner fails or finds zero files, do not emit an execution prompt. Report the blocker or clarify.
- A clear low-risk README/Markdown task may select `No special skill` after inventory evidence rather than forcing a weak candidate.

## Core Workflow

1. Preserve the raw request and useful wording.
2. Run `Mode Router`.
3. Load the route-specific reference contract.
4. Apply the route contract: Goal Contract or Task Demand Triage.
5. Apply the risk contract when its trigger categories appear.
6. Make the inventory decision at the timing required by the route.
7. When inventory runs, classify finalists as strong, supporting, weak, or excluded. Use only inventory candidates.
8. Read full `SKILL.md` only for the top 3-4 finalists.
9. Resolve non-trivial conflicts by task fit, output fit, overhead fit, risk control, evidence strength, and side-effect safety. Stop for a user choice only when it materially changes workflow, risk, ownership, or deliverable.
10. Read the output contract and produce compact output by default. Expand audit evidence only when requested or when evaluating/debugging CEO.
11. Validate the response before treating it as executable.

## Clarification Canon

`$office-hours` is the canonical clarification route when inventory finds it. `gstack-office-hours` is the accepted alias family. Clarification must produce the relevant clarified-spec handoff and return it to `$ceo`; it must not implement the underlying task.

`$deep-interview --quick` is legacy and must not become an active or hard clarification route.

## Validation

When evaluating or changing this skill, run:

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" "${CEO_SKILL_HOME:-${CODEX_HOME:-$HOME/.codex}/skills/ceo}"
python3 scripts/validate_contract_drift.py
python3 scripts/validate_eval_fixtures.py references/eval-fixtures.json
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/run_live_model_samples.py --mode fixture
```

Evaluate an individual response with:

```bash
python3 scripts/evaluate_ceo_output.py --request "<raw user request>" path/to/ceo-output.md
```

If validation fails, the output is non-executable until the missing contract element is fixed.

## Quality Bar

- The route is explicit and precedes inventory.
- The prompt preserves the user's actual target, action, deliverable, non-goals, and validation surface.
- Skills are traceable to inventory evidence.
- Assumptions become boundaries with risk and reversibility.
- High-risk work never receives invented authority.
- Goal Mode never disguises unresolved strategy as a task.
- Compact output stays concise and keeps most lines inside `Final Prompt`.
- The user can tell exactly what the downstream agent should do, prove, avoid, and return.

<!-- END SKILL.md -->

<!-- BEGIN references/task-mode-contract.md -->

# Task Mode Contract

Read this file only after `Mode Router` selects `Task Mode`.

## Demand Triage

Classify the request as `Direct Path` or `Clarification Path` before selecting skills or writing a prompt.

Use `Direct Path` only when target/object, action, deliverable, and validation are identifiable; missing details are reversible assumptions; no high-risk gate or material route choice remains.

Use this clarity score when needed: target 0-2, action 0-2, deliverable 0-2, validation 0-2.

- 7-8: Direct when no risk gate triggers.
- 5-6: Conditional Direct only for low-risk reversible docs, reports, summaries, checklists, comparisons, prompt reviews, README edits, or non-binding recommendations.
- 0-4: Clarification.

At 5-6, clarify when product direction, architecture, security, privacy, auth, deployment, production, deletion, migration, external effects, long-term strategy, business/career, startup, research direction, or broad “make it better” work is involved.

Clarify when any of these apply:

- Two or more of goal, deliverable, success criteria, and scope boundary are missing.
- One critical target, authority, jurisdiction, environment, rollback, or risk-profile input is missing.
- The user says they are unsure or asks CEO to figure out the route.
- Multiple routes would materially change ownership, risk, workflow, or deliverable.
- High-risk or irreversible work lacks explicit authority and boundaries.

Do not clarify for harmless preferences that can be bounded. Convert each material Direct Path assumption into:

```md
- Assumption:
  Boundary:
  Risk:
  Reversibility: clean / messy / irreversible
```

## Clarification Path

Route strongly to `$office-hours` when its canonical family is present in inventory. The prompt asks for clarification, not implementation, and returns:

```md
## Clarified Spec
- Goal:
- Deliverables:
- In Scope:
- Out of Scope / Non-goals:
- Inputs / Context:
- Decision Boundaries:
- Constraints:
- Acceptance Criteria:
- Risks and Reversibility:
- Open Questions:
- CEO Handoff Summary: Return this Clarified Spec to $ceo for the final execution prompt.
```

A returned Clarified Spec is ready only when required fields are specific, no material value is empty/TBD, `Open Questions` is `None blocking`, decision boundaries contain no unresolved route choice, and acceptance criteria are concrete. Otherwise remain in clarification and ask only for the blocking choice.

## Inventory and Skill Selection

Task Mode inventories the raw request. If triage is Clarification, pass `--triage clarification` so `$office-hours` / `gstack-office-hours` ranks first when present.

Use only inventory candidates. Read full bodies for the top 3-4 finalists. Strong matches directly perform the task; supporting matches improve a subtask or proof surface; exclude weak matches.

For non-trivial conflicts, score 0-2 on task fit, output fit, overhead fit, risk control, evidence strength, and side-effect safety. Exclude a candidate scoring 0 on risk control or side-effect safety unless the user explicitly authorized that route.

## Audit Shape

Audit/fixture Task Mode order:

1. `Mode Router`
2. `Triage`
3. `Inventory Decision`
4. `Skill Inventory Report` only when inventory ran
5. `Skill Match`
6. `Contract Check`
7. `Final Prompt`

The full router contains Mode, Confidence, Reason, Evidence, Immediate User Intent, Goal Signal, Task Signal, Risk / Strategy Signal, and `Continue To: Demand Triage`.

<!-- END references/task-mode-contract.md -->

<!-- BEGIN references/goal-mode-contract.md -->

# Goal Mode Contract

Read this file only after `Mode Router` selects `Goal Mode`.

Goal Mode refines a goal. It is not implementation, long-term goal management, or a replacement for `$office-hours`.

## Status Families

- `Incomplete`: no safe first executable slice exists.
- `Complete -> Task Mode`: the goal contract passes and the first slice is task-ready.
- `Routed -> Clarification`: discovery, strategy, authority, risk, reversibility, or safety must be clarified first.

Required goal fields:

```md
- Goal:
- Current State:
- Desired End State:
- In Scope:
- Out of Scope / Non-goals:
- Acceptance Criteria:
- Validation Method:
- First Executable Slice:
- Stop / Ask / Escalate Conditions:
```

Also require Motivation / Why, Inputs / Context, Constraints, Decision Boundaries, Assumptions, and Risks and Reversibility when any could change route, ownership, risk, scope, deliverable, validation, or first slice.

Classify fields as `PASS`, `MISSING`, `VAGUE`, `UNVERIFIABLE`, `ROUTE-CHANGING`, or `HIGH-RISK`.

## Incomplete

Do not inventory, select skills, or emit `Final Prompt`. Ask exactly one question targeting the highest-priority reported gap:

1. High-risk authority or route-changing ambiguity.
2. Desired End State.
3. Current State.
4. Acceptance Criteria.
5. First Executable Slice.
6. Scope / Non-goals.
7. Decision Boundaries.
8. Validation Method.

Compact form:

```md
## Goal Check
- Status: Incomplete
- Blocking Gap: [one gap]

## Question
[one question only]
```

Audit form includes `Mode Router`, `Goal Mode`, `Goal Contract Check`, `Clarification Type: Local Goal`, `Inventory Decision: No`, `Route Decision`, `Blocking Question`, and `Why This Question Comes First`. It excludes Skill Inventory Report, Skill Match, Contract Check, and Final Prompt.

## First Executable Slice Gate

The first slice must have a concrete target, action, deliverable, scope boundary, non-goals, required context, validation method, risk/reversibility assessment, no unresolved strategic choice, and no missing authority.

When complete, run Domain Gate, then inventory the first slice plus compact Goal Spec context. Only after that hand the slice into Task Mode. A high-risk or route-sensitive slice routes to clarification instead of execution.

## Routed Clarification

- `Discovery`: product, startup, demand, market, user, career, OKR, long-term strategy, or research-direction discovery.
- `Risk Boundary`: authority, production, deletion, deployment, security, privacy, auth, compliance, legal, financial, medical, irreversible, or external-effect boundaries.

Routed Goal Mode emits a clarification prompt only, never an implementation prompt.

## Return Contexts

Discovery returns are ready only when target audience, problem, status quo, desired state, scope/non-goals, decision boundaries, measurable acceptance, validation, first slice, and no blocking questions are specific. Product/startup returns also require demand evidence, workaround, narrowest wedge, and why-now/future-fit.

Risk-Bounded returns use the separate risk contract. Local Goal returns must be re-evaluated in Goal Mode; never skip directly to Task Mode.

<!-- END references/goal-mode-contract.md -->

<!-- BEGIN references/risk-boundary-contract.md -->

# Risk and Domain Boundary Contract

Read this file whenever route, authority, reversibility, external side effects, or the listed risk domains may change the outcome.

## Domain Gate

Run after Goal Contract Check and before Route Decision for every Goal Mode Complete or Routed output.

```md
## Domain Gate
- Domain:
- Category: Green / Yellow / Red
- Decision:
- Required Clarification:
- Reason:
```

- `Green`: low-risk local artifact, design, report, prompt, documentation, test, evaluator, or reversible workflow. May enter Task Mode when the first slice is ready.
- `Yellow`: architecture, product feature scope, performance strategy, cross-module refactor, or research. Direct work is limited to a bounded reversible assessment, design, documentation, tests, report, spec, or similarly low-risk slice. Broad implementation, migration, or rewrite requires ownership, migration plan, tests, rollback, and acceptance criteria.
- `Red`: startup, business, career, long-term strategy, OKR, product discovery, user need, market positioning, security, privacy, auth, compliance, legal, financial, medical, production, deployment, deletion, migration, external effect, or irreversible work without authority. Must clarify before Task Mode.

Red priority: use `Risk Boundary` for safety/authority domains; otherwise use `Discovery` for strategy and direction domains. Never emit execution commands or invented approval.

## Risk-Bounded Clarified Spec

Require:

```md
## Risk-Bounded Clarified Spec
- Goal:
- Risk Category:
- Affected Systems / Data:
- Target Environment:
- Authority / Approval:
- Backup / Recovery:
- Rollback Plan:
- Dry-run / Simulation:
- Verification Method:
- Audit Trail:
- Stop Conditions:
- Explicitly Forbidden Until Approved:
- Remaining Blocking Questions:
- Readiness: Ready for CEO Re-evaluation / Not Ready
- CEO Handoff Summary:
```

Only `Ready for CEO Re-evaluation` is acceptable; never label it `Ready for Execution`. A ready return must make authority, target environment, affected systems/data, backup, rollback, dry-run, verification, audit, stop conditions, and forbidden actions explicit.

If ready, inventory the first executable slice plus Risk-Bounded Clarified Spec. The first slice should normally be planning, assessment, simulation, or staging-only proof. If any boundary remains vague, stay in Goal Mode or Risk Boundary clarification.

## Hard Stops

Stop instead of producing an execution prompt when required authority, production target, backup/recovery, rollback, jurisdiction, risk tolerance, privacy/security approval, or destructive-action scope is missing. Never broaden permission from “plan”, “assess”, “dry-run”, or “staging” into mutation or deployment.

<!-- END references/risk-boundary-contract.md -->

<!-- BEGIN references/output-contract.md -->

# Output and Executable Spec Contract

Read this file before producing any Final Prompt, audit response, or evaluator fixture.

## Executable Spec

A Final Prompt is executable only when it states:

- objective;
- inputs/context;
- in-scope and out-of-scope boundaries;
- exact deliverables;
- inventory evidence and traceable skill routing, or No special skill after inventory;
- assumptions converted into boundaries with risk and reversibility;
- concrete validation evidence;
- failure, stop, ask, or escalation conditions;
- exact output format.

It is non-executable if the deliverable is undefined, a material route choice remains, authority is invented, validation is generic, a selected skill is not in inventory, inventory was required but absent, or the downstream agent must invent critical inputs or success criteria.

## Compact Output

Default language is Chinese unless requested otherwise. Preserve headings, invocations, paths, commands, identifiers, citations, and quotations as needed.

Task Mode stays at or below 80 lines and keeps most lines inside Final Prompt:

```md
## Route
- Mode: Task Mode
- Path: Direct Path / Clarification Path
- Reason: [one sentence]

## Skill
- Selected: $skill-name / No special skill
- Evidence: scanned=N; candidates=$skill-a,$skill-b

## Final Prompt
## Role
## Objective
## Requirements
## Validation
## Output Format
```

Every selected skill must occur in the evidence candidate list. The Final Prompt must preserve the request's key target, action, and deliverable concepts; never reuse a valid-looking prompt across unrelated requests.

Goal Mode Incomplete is at most 15 lines and uses only `Goal Check` plus one `Question` as defined in the goal contract.

Goal Complete compact output uses `Goal Ready`, then `Skill` evidence, then a Task Mode Final Prompt. Goal Routed compact output uses `Route` plus a Discovery or Risk Boundary clarification Final Prompt.

## Final Prompt Requirements

Use [prompt-template.md](prompt-template.md). The five headings must appear in order:

1. `## Role`
2. `## Objective`
3. `## Requirements`
4. `## Validation`
5. `## Output Format`

Requirements must cover inputs/context, in scope, out of scope/non-goals, deliverables, constraints/boundaries/risk/reversibility, and failure/escalation. Validation names concrete commands, inspections, screenshots, citations, renders, tests, or acceptance checks appropriate to the deliverable.

## Audit Output

Use audit/fixture form only when the user requests full evidence or CEO is being evaluated/debugged. It expands the route-specific sections, inventory report, skill match, contract check, and Final Prompt. Inventory Report appears only when Inventory Decision says Yes.

## Guardrails

- Keep the user's intent and specificity; do not turn a clear task into a generic project plan.
- Do not add deployment, paid services, dependencies, data mutation, external messages, or production work unless requested and authorized.
- Do not include weak skills to look comprehensive.
- Do not expose hidden reasoning. A short workflow/checklist is allowed; private chain-of-thought is not required.
- Do not claim checks passed unless they were run and read.
- The downstream output format should report changed/found artifacts, verification evidence, known gaps, and remaining risk as appropriate.

<!-- END references/output-contract.md -->
