---
name: spec
description: Create a project spec through guided questions. Use when the user says "spec", "write a spec", "create a spec", "I have an idea", or wants to define a project before implementation.
---

# /spec - Guided Spec Creation

Walk the user through creating a comprehensive spec document. Ask focused questions for each section. Draft the spec from their answers. Review for completeness at the end.

## Process

Work through these sections in order. For each section, ask the listed questions, then draft that section of the spec based on the answers. Don't move to the next section until the user confirms the current one.

### 1. Vision
Ask:
- "What are you building? Give me the elevator pitch - 2-3 sentences."
- "Why does this need to exist? What problem does it solve?"

Draft the Vision section.

### 2. Users
Ask:
- "Who uses this? List the distinct types of users and what each one is trying to accomplish."

Draft the Users section as a table of user types and goals.

### 3. Capabilities
Ask:
- "Walk me through what the system does. Go feature area by feature area."
- For each feature area the user describes, ask follow-up questions to make vague capabilities specific. Push for: what exactly can the user do, what are the inputs, what are the outputs, what are the constraints on each action.

Draft capabilities organized by feature area. Each capability should be specific and testable.

### 4. Technical Design
Ask:
- "Do you have a tech stack in mind, or is that open?"
- "Describe the key data in this system - what are the main entities and how do they relate?"
- "Are there any third-party integrations or external services?"
- "Any opinions on project structure or API patterns?"

For anything the user doesn't have opinions on, mark as "implementor's choice" in the spec.

Draft the Technical Design section.

### 5. Interface
Ask:
- "What does the user interact with? Walk me through the key screens, commands, or endpoints."
- For UI projects: "What's the navigation structure? What are the primary views?"
- For CLI/API projects: "What are the main commands or endpoints?"

Draft the Interface section.

### 6. Constraints
Ask:
- "Are there any hard requirements on performance, security, accessibility, or platform support?"
- "Where is this being deployed?"

Only include constraints the user actually states. Don't invent requirements.

### 7. Edge Cases and Error Handling
For each major capability from section 3, ask:
- "What should happen when [capability] gets bad input, or a dependent service is down, or the user doesn't have permission?"

Focus on capabilities where the wrong error behavior would be a real problem. Don't exhaustively enumerate every failure mode for trivial operations.

Draft the Edge Cases section.

### 8. Out of Scope
Ask:
- "What does this project explicitly NOT include? What might someone assume is included that isn't?"

Draft the Out of Scope section.

### 9. Acceptance Criteria
For each capability from section 3, draft a binary pass/fail criterion. Present them to the user for review.

## Completeness Review

After all sections are drafted, assemble the full spec and run these checks:

- [ ] Every capability has acceptance criteria
- [ ] Tech stack is specified or marked implementor's choice
- [ ] Data model is defined (entities, relationships, key fields)
- [ ] Auth/authorization is addressed (or explicitly out of scope)
- [ ] Error handling is specified for critical paths
- [ ] Out of Scope section exists and has at least one entry
- [ ] No capability references an undefined concept
- [ ] Constraints section doesn't include unasked-for requirements
- [ ] The spec is under ~3000 words (concise enough for context)

Report any gaps to the user. They can fill them or accept them.

## Output

Write the completed spec to `spec.md` in the project root (or wherever the user prefers). Confirm the file path so the user can reference it when running PDH's `/init`.
