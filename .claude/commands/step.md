---
name: step
description: Implement exactly one plan item, then stop. Use when the user says "step", "one step", "next item", or wants to advance the plan one item at a time without running the full autonomous loop.
---

# /step - Single-Item Execution

Implements the next uncompleted plan item and stops. Designed to be run in a fresh session each time to keep context lean.

## Before Starting

1. Read `.state/project.md`. Check the "Do Not" section.
2. Read `.state/plan.md`. Identify the next `[ ]` item and note which segment it belongs to.
3. If no `[ ]` items remain, report completion and stop.

## Execute

4. Read the spec document for context on this item's intent.
5. Implement the item.
6. Spawn the **evaluator** subagent with:
   - The item description
   - `git diff` since last checkpoint
   - Path to `.state/plan.md`
   - Path to the spec document
   - Instruction: "Item-level review"

## After Eval

7. Present the evaluator's report to the user.

8. **If PASS:**
   - Update `project.md` to reflect the completed item and current status.
   - Report: which item was completed, eval result, next item in the plan.
   - Stop. Tell the user to start a fresh session and run `/step` again to continue.

9. **If PARTIAL or FAIL:**
   - Address the feedback and re-trigger eval. Up to 3 retries.
   - If the item passes on retry: proceed as PASS above.
   - After 3 failures: the evaluator marks the item `[!]`. Update `project.md` to note the blockage.
   - Report what failed and what the user needs to resolve manually.
   - Stop regardless of outcome.

## Segment Boundary Check

After a PASS, check if that item was the last `[ ]` item in its segment:
- If yes, note it in the report and recommend running `/eval` with "Segment-level review" before starting the next segment in a fresh session.
- Do not run the segment review yourself — that adds context. Let the user decide.

## Why This Exists

`/run` is a full autonomous loop and accumulates context across every item, eval cycle, and retry. In long plans, this degrades model performance. `/step` keeps each session to a single item's worth of context. State is persisted to `.state/` between sessions so nothing is lost.
