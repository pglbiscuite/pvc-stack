---
name: pvc-claude-md
description: "Audits a project's CLAUDE.md on four pillars and proposes small diffs that it writes only after approval. Also captures session learnings into the file as dated lab notes and rotates lab notes past the latest 10 into LABS.md. Use when asked to 'audit my CLAUDE.md', 'audit my AGENTS.md', 'review claude.md', 'check my CLAUDE.md for problems', 'is my CLAUDE.md good', 'improve CLAUDE.md', 'update CLAUDE.md with what we learned', 'my project instructions file is a mess', 'rotate lab notes', 'compact lab notes' or 'archive old lab notes'. Not for closing a whole work set; that is pvc-end-set. Not for a first CLAUDE.md, which /init writes, or for auto memory. Not for finding lines that name missing files or commands, or instruction files that contradict each other; that is /doctor prompt-audit."
metadata:
  author: pvc
  version: "0.0.22"
license: MIT
---

<!-- SPDX-License-Identifier: MIT -->

# PVC CLAUDE.md

## The 4 Pillars

Score each pillar 0-3 (0 = missing, 1 = weak, 2 = adequate, 3 = strong). A line earns its place only when Claude could not find it by reading the repo, or would not go and look (Claude Code docs, Best practices: Tell Claude what it can't see).

1. **Knowledge Compression.** What Claude cannot work out from the repo: how to confirm work (the exact test, typecheck and lint commands, and how to run one test file), gotchas and places where the code misleads (an old pattern new code must not copy, a folder that looks unused but is live), decisions and constraints that are not in the repo, and corrections the user has had to give twice. Facts Claude finds by exploring (file listings, obvious folder structure, dependency lists, architecture overviews) count against the score: when auditing, list each such line as a removal candidate.
2. **User Preferences.** The project's own style rules, conventions, voice and banned vocabulary, in the shared file. One person's taste is a move candidate for `CLAUDE.local.md`: the audit never proposes to add a personal preference to a shared file.
3. **Capability Declarations.** What Claude cannot see about its tools: which skill, MCP server or script to prefer for a job and when, how to run the project's own scripts, and the outside services the work depends on. Claude already sees the name of each skill it can invoke and the tool names of connected MCP servers, so a bare list of names counts against the score: flag it as a removal candidate. Keep a line that says when to use which skill or tool, since the skill listing can drop descriptions when it runs out of room.
4. **Lab Notes.** Running log of what worked, what didn't, gotchas. Format: `### YYYY-MM-DD: short title` then 1-2 sentences. CLAUDE.md keeps the latest 10 entries; older ones rotate to `LABS.md`.

## Lab Notes Rotation

CLAUDE.md keeps the **latest 10 lab notes**. Older entries archive to a `LABS.md` in the same folder as that CLAUDE.md (the project root for the root CLAUDE.md). `LABS.md` is append-only: never reorder an archived entry or edit it, not even to fix style such as an em dash, and delete one only when the user asks. The one edit allowed is the removal of a secret. A rotation stops before an entry that holds a value that looks like a secret until the user decides what happens to it: name it by its line, never quoted.

Lab notes in a `CLAUDE.local.md` never rotate into the shared `LABS.md`. Their archive is `LABS.local.md` in the same folder: run the git checks of Step 3 with that name before each write to it.

Read [references/lab-notes-setup.md](references/lab-notes-setup.md) before a rotation that finds no `LABS.md` or no header line to update, and before a lab note goes into a file with no `## Lab notes` section. It holds the structure of that section and of `LABS.md`, and the first-time setup.

### When adding a new lab note (extends Step 3 of the workflow)

1. Insert the new entry at the BOTTOM of the `## Lab notes` section in CLAUDE.md (chronological: oldest first / newest last)
2. Count the entries inside the section only, from the `## Lab notes` heading to the next `## ` heading and outside code blocks. A whole-file count such as `grep -Ec '^### [0-9]{4}-'` also counts dated headings elsewhere in the file
3. If count > 10, MOVE the oldest (count - 10) entries, oldest first, from CLAUDE.md to the BOTTOM of `LABS.md`
4. When step 3 moved entries, raise the count in the section header by the number moved: ``**N older entries archived in [`LABS.md`](LABS.md).**``

If the count is exactly 10 after adding the new entry, no rotation needed.

### Manual rotation command

If user says "rotate lab notes", "compact lab notes", or "archive old lab notes" without proposing new content, run the rotation WITHOUT adding a new entry and without an audit. Move any entries beyond the latest 10 to `LABS.md` and update the header count. Show the move as a diff first, in the form of Step 4, and write after approval. Useful after manual editing or to fix drift.

## Workflow

Pick the route from the request before any step:

1. **Audit** (audit, review, check or improve a CLAUDE.md): run Steps 1 to 5.
2. **Capture** ("update CLAUDE.md with what we learned", or a session end): find the CLAUDE.md the lesson belongs to, the one with the Lab notes section or else the one at the project root, then run Steps 3 to 5. Print no scores and no audit report.
3. **Rotation** ("rotate lab notes", "compact lab notes", "archive old lab notes"): run only the manual rotation above.

In every route, a file in a user config folder (`~/.claude*`, or the folder `CLAUDE_CONFIG_DIR` names), a managed `CLAUDE.md` and a file above the start folder of Step 1 are no project files: never audit, list or change them.

If the project has an `AGENTS.md`, read [references/agents-md.md](references/agents-md.md) when Step 1 finds it, and before a first `CLAUDE.md` or `CLAUDE.local.md` is written there, since that file can stop `AGENTS.md` from loading.

### Step 1: Discovery

Find all CLAUDE.md, LABS.md, CLAUDE.local.md, LABS.local.md and AGENTS.md files, and the rule files under `.claude/rules/`. Read [references/discovery.md](references/discovery.md) and run its command, or follow its Glob and Grep form in a session with no Bash. These rules hold in both forms.

Claude Code also loads the `CLAUDE.md` and `CLAUDE.local.md` of every folder above the working folder, so inside a git repository the search starts at the repository root. Outside a git repository it starts at the working folder.

The user's home folder, a folder above it, a drive root and the root of the file system are no project: no search starts there. When git names one of those as the root, the search starts at the working folder. When the working folder is one of those too, stop: tell the user that it is no project, ask which project folder to audit, and run this step from that folder. Never search, open or list an instruction file above the start folder. Claude Code may load such a file, the user's own file and a managed file: `/context all` shows what loaded.

The search also lists a `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or rule file that is a link, and a linked `CLAUDE.md` counts as a `CLAUDE.md` in every later step. Read the rule files of a linked rules folder when its target lies inside the start folder, also when git ignores that target. Never follow a link out of the start folder: name a link whose target lies outside it in the report with the words not read, and open or list nothing behind it.

Inside a git repository, an instruction file that git ignores in a subfolder, such as a virtual environment or a vendor folder, is no project file: leave it out of the audit. These files stay in, ignored or not: the instruction files of the working folder, of every folder above it up to the start folder and of the `.claude` folders of those, and every `CLAUDE.local.md` and `LABS.local.md`. Claude Code loads its instructions from the working folder and the folders above it at launch. A file that the `claudeMdExcludes` setting leaves out is left out too: take that one key from `.claude/settings.json` and `.claude/settings.local.json` of the start folder, and never print another value of those files. Name each file left out and its reason in one line of the report. Say in that line which settings files were read, that the settings of the user and of an organization were not read and, with no repository root, that ignored files could not be told apart. Never propose an edit to a file left out or an import of it, and never let it start the `AGENTS.md` steps.

`CLAUDE.md` is shared with the team. `LABS.md` is the lab notes archive (also shared, but rarely loaded into context). `CLAUDE.local.md` is personal, but git ignores it only when an ignore rule lists it, such as a line in the project's `.gitignore`. `AGENTS.md` is the instruction file other coding agents read.

A rule file under `.claude/rules/` with no `paths` field in its frontmatter loads at launch with the same priority as `.claude/CLAUDE.md`. Read the rule files beside each CLAUDE.md before scoring: a style rule or a gotcha kept there counts for its pillar, and the audit proposes no addition that a rule already holds. The start folder is the project, also when it lies under `.claude/worktrees/`. A checkout under `.claude/worktrees/` below the start folder is a copy of the project for another session: skip its files, say in the report which worktrees were skipped, and propose no edit inside them.

### Step 2: Audit

Read each CLAUDE.md from disk with the Read tool, since the copy loaded into the session has its block-level HTML comments stripped. In every file read, flag a value that looks like a key, a token, a password or a connection string, and never quote a line that holds one, in the report or in a diff. When Pillar 4 is missing or a comment holds an instruction, read [references/lab-notes-setup.md](references/lab-notes-setup.md) for what to propose. For each CLAUDE.md, score the 4 pillars, then read [references/report-shapes.md](references/report-shapes.md) and print the report in its shape.

The first line of the report gives the file and line of each flagged value, with the advice to remove it and revoke it. One line lists the instruction files in the folders above the working folder, up to the repository root. With no repository root it says that they were not searched. The token estimate includes imports, and the target is under 200 lines. The report ends with three lists:

- **Recommendations:** specific additions for each missing or weak pillar.
- **Removal candidates:** each line Claude can find in the repo or already sees, quoted, with its reason.
- **Move candidates:** a multi-step procedure, for a skill. A rule for one part of the code, for a rule file with `paths`. One person's preference, for `CLAUDE.local.md`.

### Step 2b: Sync Project Structure (if markers present)

If a CLAUDE.md holds a `STRUCTURE:BEGIN` marker, read [references/structure-sync.md](references/structure-sync.md) and follow it as part of that file's audit; without the marker, skip this step.

### Step 3: Capture Session Learnings (if applicable)

If the user is at session end or asks to "update CLAUDE.md with what we learned", reflect on what was missing earlier in the session: bash commands discovered, patterns followed, gotchas hit, workflows that worked or failed. Draft additions that would help future sessions.

Before drafting, strip private detail from every proposed line. Secrets (API keys, tokens, passwords, connection strings) never go into any instruction file, `CLAUDE.local.md` included, since Claude Code loads these files into every session and into subagents: name the environment variable or the secret store that holds the value instead. Absolute machine paths (home folders, drive letters) and client or customer names stay out of CLAUDE.md, which is committed and shared. When a lesson needs one of those to make sense, propose it for `CLAUDE.local.md` instead and say so in the diff. One person's preference goes to `CLAUDE.local.md`, never into a shared file. Before each write to a `CLAUDE.local.md`, run `git -C "<its folder>" check-ignore -q -- CLAUDE.local.md`, so that git checks that file from any working folder. Exit 0 means it is ignored and untracked. Any other result, the error outside a git repository included: add the line `CLAUDE.local.md` to the project's `.gitignore` in the same diff, and when `git -C "<its folder>" ls-files -- CLAUDE.local.md` prints the name, the file is tracked already, so keep the private detail out of it and tell the user.

For each new lab note: follow the rotation steps above so CLAUDE.md stays at <=10 entries.

### Step 4: Propose Targeted Updates

Show diffs before editing. Read [references/report-shapes.md](references/report-shapes.md) and print each update and each rotation note in its shapes. Show one update for each addition, removal or move, with a one-line reason. Quote a removal as it stands, or give its line number when it holds a secret.

A move is a removal in the CLAUDE.md and an addition in the target: a skill at `.claude/skills/<name>/SKILL.md` with a `description` that says when to use it, a rule file under `.claude/rules/` with a `paths` field, or `CLAUDE.local.md`. Show both sides as diffs, and write neither before approval.

If the rotation will run (entries about to exceed 10), also show the rotation note, with one **Entry being archived** line for each entry that moves.

Keep additions minimal. Avoid verbose explanations, things obvious from the code, one-off fixes unlikely to recur, or generic best practices. The private-detail rule of Step 3 holds for every addition, also those that come from the audit.

### Step 5: Apply with Approval

Ask before writing. Only edit files the user approves. After applying, suggest the user keep a brief Lab Notes entry going forward.

## Style

Follow the existing style rules in the target CLAUDE.md. Read them first if any exist. For a file with no style rules, default to plain, concrete instructions a reader can check, simple words, short sentences, and no em dashes in new content.
