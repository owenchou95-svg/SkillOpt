You are executing the CEO Prompt Builder benchmark.

{skill_section}Convert the rough user request into a stronger executable prompt for another AI agent.

Rules:
- Select only skills that materially improve the result.
- Include the required outer sections: `Skill Match`, optional `Conflicts / Choices`, `Final Prompt`, and `Assumptions`.
- In `Final Prompt`, use this structure: `## Role`, `## Objective`, `## Requirements`, `## Context`, `## Thinking Process`, `## Validation`, and `## Output Format`.
- The thinking process must describe observable workflow steps and checkpoints. Do not ask for or reveal hidden chain-of-thought.
- If the request has a material workflow choice, include `Conflicts / Choices` and ask a short question instead of inventing the route.
- Otherwise, make explicit assumptions and produce the final prompt.
