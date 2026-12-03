<!-- SPDX-License-Identifier: MIT -->

# Report Shapes

Read this before Step 2 prints an audit report, and before Step 4 or a manual rotation shows an update or a rotation note. Print in these shapes. The rules for what goes into each are in SKILL.md.

## Audit report (Step 2)

```markdown
## CLAUDE.md Audit Report
**Secrets:** [none seen | file and line of each flagged value: remove it and revoke it]
**File:** [path, and the target when the file is a link]
**Above the working folder:** [instruction files in the folders above it, up to the repository root | none | not searched: no repository root]
**Worktrees skipped:** [names of the checkouts under `.claude/worktrees/` of the start folder | none]
**Left out:** [none | each file with its reason: git ignores it, or `claudeMdExcludes` leaves it out | each link that was not followed: not read]; settings read: only [start folder]/.claude/settings.json and settings.local.json; user and managed settings not read[; no repository root, so ignored files could not be told apart]
**Token estimate:** ~[N] tokens, imports included; [L] lines (target under 200)
**Lab notes:** [latest count] in CLAUDE.md, [archived count] in LABS.md; [when CLAUDE.local.md holds lab notes: its count, and the archived count in LABS.local.md]
**Structure:** [in sync | drifted (N changes) | no STRUCTURE markers]

| Pillar | Score | Status |
|--------|-------|--------|
| Knowledge Compression | [0-3] | [Missing/Weak/Adequate/Strong] |
| User Preferences | [0-3] | [Missing/Weak/Adequate/Strong] |
| Capability Declarations | [0-3] | [Missing/Weak/Adequate/Strong] |
| Lab Notes | [0-3] | [Missing/Weak/Adequate/Strong] |

**Overall:** [N]/12

### Recommendations
[Specific additions for each missing or weak pillar]

### Removal candidates
[Each line Claude can find in the repo or already sees, quoted, with its reason]

### Move candidates
[A multi-step procedure, for a skill. A rule for one part of the code, for a rule file with `paths`. One person's preference, for `CLAUDE.local.md`]
```

## Update (Step 4)

````markdown
### Update: ./CLAUDE.md
**Why:** [one-line reason]

```diff
+ [an addition, kept brief]
- [a removal candidate, quoted as it stands, or its line number when it holds a secret]
```
````

## Rotation note (Step 4)

```markdown
### Rotation: oldest entry moves to LABS.md
**Entry being archived:** YYYY-MM-DD: short title
```
