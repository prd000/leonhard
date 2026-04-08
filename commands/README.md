# User-Defined Commands

Place `.md` files here to add custom slash commands to Leonhard.

Each file becomes a `/command-name` in the REPL (filename without `.md` extension).

The markdown content is injected as the system prompt for the agent when the command is invoked. Arguments passed after the command name are provided as additional context.

## Example

`commands/review.md` → available as `/review` in the REPL.

```
leonhard> /review src/main.py
```
