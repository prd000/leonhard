---
name: resume
description: Orient to project state at session start. Use when the user says "resume", "where were we", "what's the status", or starts a new session.
---

# /resume - Session Orientation

1. Read `.state/project.md`.
2. Read last 3 entries from `.state/log.md`.
3. Read `.state/plan.md` - count completed vs total items.
4. Check `git status` for uncommitted changes.

5. Present a brief orientation:
   - Current status (1-2 sentences from project.md)
   - Plan progress: X/Y items complete, current segment
   - Last session summary (from most recent log entry)
   - Next item to implement
   - Any notable git state

6. Ask: "Continue with /run, or work on something specific?"
