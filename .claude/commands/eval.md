---
name: eval
description: Trigger evaluator review on recent work. Use when the user says "eval", "review", "check this", or wants work evaluated outside the /run loop.
---

# /eval - Manual Evaluation

1. Determine scope:
   - What was the goal of the work?
   - What files changed? (`git diff` against last checkpoint or eval)
2. Spawn the **evaluator** subagent with the goal, diff, and paths to `plan.md` and spec.
3. Present the evaluator's report.
4. The evaluator updates `plan.md` if the work corresponds to a plan item.
