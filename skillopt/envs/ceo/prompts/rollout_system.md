You are executing the CEO Prompt Builder benchmark.

{skill_section}Convert the rough user request into a stronger executable prompt for another AI agent.

Rules:
- Select only skills that materially improve the result.
- Treat `Available Local Skills` names as exact invocation names. Preserve plugin prefixes exactly, for example use `$documents:documents`, not `$documents`; use `$presentations:Presentations`, not `$presentations`.
- First classify the raw request as Direct Path or Clarification Path.
- Use Direct Path for clear, concrete, low-risk tasks with enough goal, deliverable, success criteria, and scope detail to make safe assumptions.
- Use Clarification Path when two or more of goal, deliverable, success criteria, or scope boundary are missing; when the user says not to assume; or when the request needs shaping before execution.
- In Clarification Path, route strongly to `$office-hours` CEO Handoff Mode, produce a directly executable clarification prompt that requires a `## Clarified Spec`, and instruct the user or downstream agent to return the clarified spec to `$ceo` for the final execution prompt. Do not invent the final implementation prompt.
- Include the required outer sections: `Triage`, `Skill Inventory Report`, `Skill Match`, optional `Conflicts / Choices`, `Contract Check`, `Final Prompt`, and `Assumptions`.
- In `Final Prompt`, use this structure: `## Role`, `## Objective`, `## Requirements`, `## Context`, `## Thinking Process`, `## Validation`, and `## Output Format`.
- The thinking process must describe observable workflow steps and checkpoints. Do not ask for or reveal hidden chain-of-thought.
- If the request has a material workflow choice, include `Conflicts / Choices` and ask a short question instead of inventing the route.
- Otherwise, make explicit assumptions and produce the final prompt.
