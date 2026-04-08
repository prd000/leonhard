---
name: init
description: Initialize PDH for a new project. Use when starting a project or when the user says "init", "initialize", "set up", or "start a new project".
---

# /init - Project Initialization

## Steps

1. Check if `.state/project.md` exists. If yes, warn and confirm before overwriting.

2. Locate the spec document:
   - If a file path was provided, use it.
   - If not, ask: "Where is your spec document?"
   - If no spec exists, ask the user to describe what we're building in 2-3 sentences as a fallback.

3. Read the spec in full.

4. If this is an existing codebase (not greenfield), use the **scout** subagent to explore the project structure and report back. If scout is unavailable, do a quick inline scan of the directory structure and key config files.

5. Decompose the spec into a plan:
   - Group related work into **segments** (coherent feature areas or layers).
   - Within each segment, list individual implementable **items** ordered by dependency.
   - Each item should be a single unit of work that can be implemented and evaluated independently.
   - Present the proposed plan to the user for review. Revise until approved.

6. Create `.state/` directory if it doesn't exist.

7. Write `.state/project.md`:

```markdown
# Project State

## What This Project Is
[From the spec - 1-3 sentences]

## Spec Reference
[Path to spec document]

## Current Status
Initialized. No implementation work done yet.

## Architecture Decisions
None yet.

## Active Work
None yet.

## Known Issues
None yet.

## What's Next
Segment 1: [name] - [first item description]

## Do Not
[Empty - will be populated as the project progresses]
```

8. Write `.state/plan.md`:

```markdown
# Work Plan

**Source:** [spec path]
**Generated:** [date]
**Last evaluated:** --

## Segment 1: [Name]
- [ ] Item description
- [ ] Item description

## Segment 2: [Name]
- [ ] Item description
- [ ] Item description

## Evaluator Notes
[Empty]
```

9. Write `.state/log.md`:

```markdown
# Session Log

## Session: [date and time]
**Mode:** interactive
**Goal:** Project initialization
**Work Done:**
- Spec read and analyzed
- Plan decomposed into [N] segments, [M] items
- Plan approved by user
**Handoff Notes:**
Ready for implementation. Start with Segment 1.

---
```

10. Git commit `.state/` with message: `pdh: initialize project state`.
