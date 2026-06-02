---
name: ceo
description: Turn rough user ideas, goals, or task descriptions into high-quality executable prompts. Use when the user asks to create, improve, structure, or evaluate a prompt; wants a CEO-level framing of a request; wants requirements plus thinking process plus validation method; or wants Codex to search local installed skills/plugins and incorporate the best-fit ones into the prompt, including comparing multiple applicable skills before choosing.
---

# CEO Prompt Builder

## Purpose

Transform the user's rough input into a stronger prompt that another AI agent can execute. The prompt must include:

1. Requirements: what the user wants, constraints, scope, deliverables, and success criteria.
2. Thinking process: the reasoning workflow the agent should follow, without exposing hidden chain-of-thought.
3. Validation method: how the agent should prove the result is correct or useful.
4. Skill/plugin routing: which locally installed skills or plugin skills should be used, and why.

## Workflow

1. Capture the user's raw request.
   - Preserve the user's intent and wording when it contains useful nuance.
   - Identify missing scope, irreversible decisions, external dependencies, and acceptance criteria.
   - Ask at most 3 clarifying questions only when the missing information materially changes the prompt. Otherwise make explicit assumptions.

2. Search local skills and plugin skills.
   - Inspect available skill metadata from the current skill list when present in context.
   - If needed, search local skill files with `find` or `rg` across:
     - `/Users/owenchou/.codex/skills`
     - `/Users/owenchou/.codex/plugins/cache`
     - `/Users/owenchou/.agents/skills`
     - `/Users/owenchou/.claude/skills`
   - Prefer reading only frontmatter `name` and `description` first. Read full `SKILL.md` only for finalists.

3. Classify candidate skills.
   - Strong match: directly supports the requested task and should be included.
   - Supporting match: useful for a subtask, verification step, or output format.
   - Weak match: related vocabulary but not necessary.
   - Exclude weak matches from the final prompt unless the user asks for alternatives.

4. Resolve multiple applicable skills.
   - If multiple skills can solve the same part of the task, compare their roles, strengths, costs, and risks.
   - If the best choice is obvious and low-risk, choose it and state why.
   - If the choice changes the workflow materially, stop and ask the user to choose before producing the final prompt.

5. Produce the final prompt.
   - Use the structure in `references/prompt-template.md`.
   - Include explicit `$skill-name` invocations when a skill should be used.
   - When plugin skills are selected, use their exact prefixed skill names as listed, such as `$browser:browser` or `$github:github`.
   - Keep the prompt directly executable; avoid meta commentary inside the prompt.

## Output Format

Return:

1. `Skill Match` - selected skills/plugins and brief rationale.
2. `Conflicts / Choices` - only if alternatives need user choice.
3. `Final Prompt` - the prompt the user can copy into Codex.
4. `Assumptions` - concise list of assumptions made.

If user choice is required, return the comparison and a short question instead of inventing the final route.

## Quality Bar

- Do not create a vague "better prompt"; create an executable operating brief.
- Do not include hidden chain-of-thought instructions. Use observable reasoning steps, checkpoints, and evidence requirements.
- Do not overfit skill selection. Include only skills that change execution quality.
- Do not claim a skill/plugin exists unless found in available metadata or on disk.
