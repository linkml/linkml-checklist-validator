# Skills for agents

Copy these into a project's `.claude/skills/` so its agents use LCV well:

- [write-rubric](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/write-rubric/SKILL.md):
  author a project's rubric as a LinkML schema.
- [fill-rubric](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/fill-rubric/SKILL.md):
  fill in a rubric honestly, with real reasons and verbatim evidence, then run `lcv check`.
- [setup-github-repo](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/setup-github-repo/SKILL.md):
  adopt LCV in a repository, including a
  [ready-to-copy CI workflow](https://github.com/linkml/linkml-checklist-validator/blob/main/templates/github/lcv-checklists.yml).
