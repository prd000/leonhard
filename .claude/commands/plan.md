---
name: plan
description: Create or update the work plan. Use when the user says "plan", "replan", "update the plan", or wants to modify the work plan.
---

# /plan - Work Planning

**If no `.state/plan.md` exists:**
1. Read `project.md` and the spec document.
2. Decompose into segments (feature areas) and items (implementable tasks).
3. Order by dependency within and across segments.
4. Present to user for approval.
5. Write `.state/plan.md`.

**If `.state/plan.md` exists:**
1. Read current plan.
2. Ask what needs to change.
3. Update the plan.
4. Show the changes and get confirmation.

Segment and item format:

```markdown
## Segment N: [Name]
- [ ] Item description
- [ ] Item description
```

Status markers: `[ ]` pending, `[x]` complete, `[~]` partial, `[!]` flagged for user.
