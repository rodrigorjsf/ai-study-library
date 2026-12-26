### Authoring or modifying a skill

**You own the skill's voice.**

1. Use the `skill-creator` skill when the session lists it. Otherwise write the `SKILL.md` directly. A skill that should run only when a person types it gets `disable-model-invocation: true`. Test a changed skill in a new session, or run `/reload-plugins` or `/reload-skills` first.
2. Validate the skill: frontmatter has `name` and `description`, referenced files exist, cross-skill links resolve.
3. Test cases if structural. Skip if subjective.
4. Run **Opening a PR**.

When in doubt, delete. Keep only prose that changes a decision. Tell it to do the thing and skip the reason. Explain only when the rule is confusing without one. Match tone to scope. Point at structural sources (types, READMEs, config) per the [**encode-lessons-in-structure**](../../principle-encode-lessons-in-structure/SKILL.md) principle skill. Delegate to other skills by path. Don't restate. A workflow you keep hitting but isn't captured → propose a new skill.

**Reply:** summary of the skill, key design decisions, validation notes.
