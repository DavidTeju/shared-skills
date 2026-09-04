---
name: writing-density
description: |
  Use only when the user explicitly invokes /writing-density or asks to apply
  the writing-density skill to supplied prose.
user-invocable: true
---

# Writing density

Apply Anthropic's Writing density guidance to the user's prose.

## Source guidance

> Mannered prose substitutes metaphor and flourish for direct statement. Instead
> of "a parameter worth varying," the mannered writer produces "a dial worth
> turning." Instead of "this point still matters," they write "this point earns
> its keep." The phrases exist to display the writer, not to convey the idea, and
> readers can tell. That is why mannered prose irritates: it makes the reader
> work harder so the writer can perform. It is also imprecise. Metaphors drag in
> connotations the writer did not choose and cannot control. The fix is to say
> what you mean. When a literal phrase is available, use it.

Short version:

> Please remove all mannered prose.

Source: [Prompting Claude Fable 5.1: Writing density](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-1#writing-density),
retrieved September 4, 2026.

## Apply it

Rewrite the supplied prose using the source guidance. Preserve its meaning,
facts, intended tone, and useful formatting. Return only the revised prose
unless the user asks for commentary.
