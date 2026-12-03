<!-- SPDX-License-Identifier: MIT -->

# Lab Notes Setup

Read this before a rotation that finds no `LABS.md` or no header line to update, before a lab note goes into a file with no `## Lab notes` section, when Pillar 4 is missing, and when an audit finds an instruction inside an HTML comment. The rotation rules themselves are in SKILL.md.

## The two files

**`CLAUDE.md`** (Lab notes section structure):
```markdown
## Lab notes

Showing the latest 10. **N older entries archived in [`LABS.md`](LABS.md).** New lab notes get added here; once the count exceeds 10, the oldest rotates to `LABS.md` (handled by `/pvc-claude-md`). Grep both files when looking up historical findings.

When a mistake is made, a dead end is hit, or a non-obvious approach pays off, add an entry at the bottom of this section: `### YYYY-MM-DD: short title`, then 1-2 sentences on what happened and what to do (or not do) next time. Leave out secrets, machine paths and client names.

### YYYY-MM-DD: oldest entry title
body...

[9 more entries, newest at bottom]
```

**`LABS.md`** (full structure):
```markdown
# Archived Lab Notes

Older lab notes rotated out of `CLAUDE.md`. `CLAUDE.md` keeps the latest 10 entries; everything older is archived here, oldest at top, newest at bottom. This file is append-only: entries are never edited or reordered once archived, except to remove a secret. Grep both files when looking up past findings.

### YYYY-MM-DD: oldest archived entry title
body...

[all older entries, oldest at top, newest at bottom]
```

## First-time setup

If `LABS.md` doesn't exist:
1. Count lab notes in CLAUDE.md
2. If count > 10: create `LABS.md` with the archive header from the "The two files" section, move entries 1 through (count - 10) to `LABS.md` (oldest first), update CLAUDE.md's Lab notes section header
3. If count <= 10: do nothing; the rotation kicks in only after the 11th entry is added

Never create `LABS.md` under `.claude/rules/`: Claude Code loads every `.md` file there as a rule. For lab notes kept in a rule file, the archive is the `LABS.md` at the project root.

For lab notes in a `CLAUDE.local.md`, the archive is `LABS.local.md` in the same folder. Use the same two structures with the names `CLAUDE.local.md` and `LABS.local.md`, and run the git checks of Step 3 with the name `LABS.local.md` before each write to it.

## Lab Notes Meta-Prompt

If Pillar 4 is missing, propose adding to the bottom of CLAUDE.md:

```markdown
## Lab notes

When a mistake is made, a dead end is hit, or a non-obvious approach pays off, add an entry at the bottom of this section: `### YYYY-MM-DD: short title`, then 1-2 sentences on what happened and what to do (or not do) next time. Leave out secrets, machine paths and client names.

<!-- When this section holds more than 10 entries, /pvc-claude-md moves the oldest to LABS.md in this folder. -->
```

Claude Code strips block-level HTML comments from a CLAUDE.md when it loads the file into Claude's context, so an instruction inside one does not reach Claude through the loaded file. Keep a comment for notes to people only, and where an audit finds an instruction inside a comment (such as an older form of this prompt), propose it as visible text. Leave the STRUCTURE markers as they are.
