---
name: spec-review
description: Review an existing spec for completeness before PDH implementation. Use when the user says "review my spec", "check the spec", "is this spec ready", or has a spec they want validated.
---

# /spec-review - Spec Completeness Review

Review an existing spec document against PDH's requirements for autonomous implementation. Flag gaps that could cause the implementor to guess.

## Steps

1. Ask the user for the spec file path. Read it in full.

2. Check each section for presence and quality:

**Vision** - Is there a clear statement of what and why?
- Missing: "No vision statement. What are we building and why?"
- Vague: "Vision is too broad to guide implementation. Can you narrow it?"

**Users** - Are user types and goals defined?
- Missing: "No user definitions. Who uses this system?"
- Vague: "User goals aren't specific enough for the implementor to build the right flows."

**Capabilities** - Are features specific and testable?
- Missing: "No capabilities defined."
- Vague: flag each capability that uses words like "manage", "handle", "support" without defining what those mean concretely.

**Technical Design** - Is the stack specified?
- Missing entirely: "No technical design. The implementor will choose everything."
- Partial: flag each unspecified element (stack, data model, API design, integrations).
- Not a blocker if marked "implementor's choice" - just flag it.

**Data Model** - Are entities, relationships, and key fields defined?
- Missing: "No data model. The implementor will invent the schema."
- Incomplete: flag entities mentioned in capabilities but not defined in the data model.

**Interface** - Is the interaction surface defined?
- Missing: "No interface definition. The implementor will design the UI/CLI/API surface."
- Partial: flag capabilities that have no corresponding interface element.

**Constraints** - Are non-functional requirements stated?
- Missing: acceptable if intentional. Note it but don't flag as a gap.

**Edge Cases** - Are error paths specified?
- Missing entirely: "No error handling defined. The implementor will decide all error behavior."
- Partial: flag critical capabilities with no error handling specification.

**Out of Scope** - Is the scope fenced?
- Missing: "No out of scope section. The implementor may build features you didn't want."

**Acceptance Criteria** - Is "done" defined per capability?
- Missing: "No acceptance criteria. The evaluator won't know what to check against."
- Partial: flag capabilities without criteria.

3. Summarize findings:
   - Sections present and complete
   - Gaps found (with severity: blocker vs warning)
   - Estimated risk if gaps aren't addressed (which decisions will the implementor make alone?)

4. Ask the user if they want to address any gaps now. If yes, walk through each gap and update the spec.
