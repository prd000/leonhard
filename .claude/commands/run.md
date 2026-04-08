---
name: run
description: Start autonomous implementation. Use when the user says "run", "start building", "go", "implement", or wants to begin autonomous execution from the plan.
---

# /run - Autonomous Execution Loop

Read `.state/plan.md` and `.state/project.md` before starting.

## Loop

For each uncompleted item in plan order:

1. **Pick** the next `[ ]` item. Note which segment it belongs to.
2. **Read** `project.md` for context. Check "Do Not" section.
3. **Read** the spec if you need clarity on the item's intent.
4. **Implement** the item.
5. **Eval** - spawn the **evaluator** subagent with:
   - The item description
   - `git diff` since last eval
   - Path to `.state/plan.md`
   - Path to the spec document
   - Instruction: "Item-level review"
6. **Read** the evaluator's report and the updated `plan.md`.
7. If **PASS**: continue to the next item.
8. If **FAIL** or **PARTIAL**: address the feedback, then re-trigger eval. Up to 3 retries. After 3 failures, the evaluator marks the item `[!]` and adds notes. Move on.

**After completing all items in a segment:**

9. Spawn the **evaluator** with:
   - The segment name and all items in the segment
   - All files touched across the segment
   - Path to plan and spec
   - Instruction: "Segment-level review. Check integration across all items in this segment. Verify the segment's feature area works as a coherent whole against the spec."
10. If the segment review surfaces issues, fix them before starting the next segment. Evaluator re-reviews until the segment passes or issues are flagged `[!]`.

**Every 3 completed items**, update `project.md` with current status (mini-checkpoint - no log entry, no user prompt).

**When no `[ ]` items remain**, report completion and stop.

## Interruption Recovery

If a session is interrupted, `/run` resumes from the first `[ ]` item in `plan.md`. The evaluator's updates to `plan.md` and the mini-checkpoints to `project.md` ensure minimal rework.

## Failure Escalation

Items marked `[!]` are skipped on subsequent runs. The user must address them manually (fix the issue, then run `/eval` on the fix) or remove them from the plan.
