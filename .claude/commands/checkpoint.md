---
name: checkpoint
description: Save session state manually. Use when the user says "checkpoint", "save", "that's it", "done for now", "wrap up", or is ending a session.
---

# /checkpoint - Manual Session Save

1. **Summarize** the session:
   - What was the goal?
   - What was completed?
   - What was deferred?
   - Issues encountered?
   - Handoff notes for next session?

2. **Show** the summary to the user. Allow edits.

3. **Append** to `.state/log.md`:

```markdown
## Session: [date and time]
**Mode:** autonomous / interactive
**Goal:** [goal]
**Work Done:**
- [completions]
**Eval Results:**
- [summary of evaluator findings if any]
**Deferred:**
- [incomplete or unstarted items]
**Issues Encountered:**
- [problems and resolutions]
**Handoff Notes:**
[context for next session]

---
```

4. **Rewrite** `.state/project.md` to reflect current reality. Update all sections.

5. If `log.md` exceeds 15 entries, move older entries to `.state/log-archive.md`.

6. Git commit `.state/` with message: `pdh: checkpoint - [brief summary]`.
