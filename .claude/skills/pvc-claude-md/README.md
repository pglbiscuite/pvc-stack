# pvc-claude-md

<p align="center"><img src="assets/pvc-claude-md-banner.jpg" alt="pvc-claude-md"></p>

![version](https://img.shields.io/badge/version-v0.0.22-blue) ![type](https://img.shields.io/badge/Claude%20Code-skill-7C5CFF) ![license](https://img.shields.io/badge/license-MIT-green)

> Audit, optimize, update, and rotate CLAUDE.md files. Pro Vibe Coding's all-in-one CLAUDE.md tool.

`pvc-claude-md` (display name: **PVC CLAUDE.md**) is a Claude Code skill that keeps your `CLAUDE.md` honest. It scores the file against a 4-pillar quality framework, proposes concrete diffs for whatever is weak, captures what a session learned, and rotates stale lab notes out to a sibling `LABS.md` so per-session context stays cheap. Made by Pro Vibe Coding for anyone who runs long Claude Code sessions and watches their CLAUDE.md drift over time.

## Table of contents

- [Why this exists](#why-this-exists)
- [What it does](#what-it-does)
- [The 4 pillars](#the-4-pillars)
- [Install](#install)
- [Usage](#usage)
- [Lab notes rotation](#lab-notes-rotation)
- [How it compares](#how-it-compares)
- [Output rubric](#output-rubric)
- [Known limitations](#known-limitations)
- [Changelog](#changelog)
- [License](#license)

## Why this exists

Most CLAUDE.md files drift. Three problems compound over a project's life:

1. **Lines Claude does not need.** Folder listings and other facts that Claude can find by reading the repo fill the file, and every session pays for them.
2. **Missing capability notes.** Claude sees which skills and MCP tools you have, but not which one to prefer for a job or how your project's scripts run, so it reinvents work you already automated.
3. **No memory of past failures.** The same dead ends get hit again because nothing recorded them.

This skill works on all three. An audit scores four pillars and lists the lines Claude can find by itself, a capture writes down what a session learned as dated lab notes, and a rotation moves old lab notes to `LABS.md`.

It does not look for lines that name a missing file or command, or for instruction files that contradict each other. `/doctor prompt-audit` does that: the Claude Code docs (the page on CLAUDE.md and memory, under Audit your instruction files) say that it looks for "references to files or commands that don't exist, and files that contradict each other".

## What it does

- **Audits** an existing `CLAUDE.md` against 4 pillars and returns a scored report (0 to 12).
- **Sees the whole project.** Inside a git repository the search starts at the repository root, so a session started in a subfolder still audits the root file (v0.0.22+).
- **Flags secrets and moves.** The report names the file and line of a value that looks like a secret and never quotes it. It also lists the lines that fit better in a skill, a rule file or `CLAUDE.local.md` (v0.0.22+).
- **Suggests targeted diffs** for whatever pillar is missing or weak, kept minimal.
- **Captures session learnings** as dated lab notes so the next session inherits them.
- **Rotates lab notes** so `CLAUDE.md` holds the latest 10 while older history archives to `LABS.md` (v0.0.2+).
- **Syncs the project structure block** when `CLAUDE.md` carries `STRUCTURE:BEGIN`/`STRUCTURE:END` markers: every audit compares the block (mermaid folder diagram, folder notes) against the real folder listing and regenerates it on drift (v0.0.4+).

## The 4 pillars

Each pillar scores 0 to 3: 0 = missing, 1 = weak, 2 = adequate, 3 = strong.

| Pillar | Covers |
|---|---|
| Knowledge Compression | What Claude cannot work out from the repo: the exact test, typecheck and lint commands, gotchas and misleading code, decisions that are not in the repo. Folder listings and other facts Claude finds by exploring count against it |
| User Preferences | The project's own style rules, conventions, voice and banned vocabulary, in the shared file. One person's taste is a move candidate for `CLAUDE.local.md` |
| Capability Declarations | Which skill, MCP server or script to prefer for a job and when, how to run your scripts, the outside services the work depends on. A bare list of skill or MCP server names counts against it, since Claude already sees the names. A line that says when to use which one is kept |
| Lab Notes | Running log of what worked, what did not, gotchas |

The scoring follows the Claude Code docs. Best practices (Tell Claude what it can't see, and Keep CLAUDE.md short) says to write down only what Claude cannot find by reading the repo, or would otherwise spend time finding again every session. The docs page on CLAUDE.md and memory says `/doctor` cuts content Claude can derive from the codebase and keeps pitfalls, rationale and conventions. The same page says to move a multi-step procedure to a skill and an entry that only matters for one part of the codebase to a path-scoped rule, and to keep personal preferences out of the shared file. The audit lists such lines as move candidates.

## Install

This is a Claude Code skill. Pick the path that matches where you want it available.

**From the pvc-stack repo:** clone `https://github.com/pglbiscuite/pvc-stack`, then copy the folder `.claude/skills/pvc-claude-md` to one of the places below. Keep the folder name `pvc-claude-md`. The `name` field in SKILL.md sets the command `/pvc-claude-md`, the folder name also invokes the skill, and the Agent Skills standard requires a folder name that matches `name`.

### Project-local (one repo)

Drop the folder into the repo's `.claude/skills/`:

```
your-project/
├── CLAUDE.md         (latest 10 lab notes)
├── LABS.md           (archived lab notes, auto-created on first rotation)
└── .claude/
    └── skills/
        └── pvc-claude-md/
            ├── SKILL.md
            ├── README.md
            ├── references/      (AGENTS.md, discovery, lab notes setup, report shapes, structure sync)
            ├── assets/          (README artwork)
            └── REQUIREMENTS.md
```

### Personal (all your projects)

Copy the `pvc-claude-md/` folder to `~/.claude/skills/` for user-global access across every project.

### Polyrepo / monorepo

Place it once at `.claude/skills/pvc-claude-md/` in the repository root. A session started in any folder of that repository loads it, because Claude Code looks for project skills in every parent folder up to the repository root. A copy in a subfolder's `.claude/skills/` loads once Claude reads or edits a file in that subfolder.

### As part of a plugin

If you bundle PVC skills as a Claude Code plugin, include `pvc-claude-md/` in the plugin's `skills/` directory. Claude Code auto-discovers skills in that folder when the plugin loads.

### Verify

Claude Code picks up a project or personal skill folder in the running session. Ask "What skills are available?" and confirm `pvc-claude-md` appears, or type `/pvc-claude-md`. If it does not show, run `/reload-skills`. For a plugin install, run `/reload-plugins` after the change.

## Usage

Trigger it with plain language. Any of these work:

- "audit my CLAUDE.md" or "audit my AGENTS.md"
- "review my CLAUDE.md" or "check my CLAUDE.md for problems"
- "improve my CLAUDE.md"
- "update CLAUDE.md with what we learned"
- "is my CLAUDE.md good?"
- "my project instructions file is a mess"
- "rotate lab notes", "compact lab notes", or "archive old lab notes"

It is not the skill for closing a whole work set (pvc-end-set does that), for writing a first CLAUDE.md (`/init` does that), or for auto memory.

### Example

```
You: audit my CLAUDE.md
```

Agent response:

```markdown
## CLAUDE.md Audit Report
**Secrets:** none seen
**File:** ./CLAUDE.md
**Above the working folder:** none
**Worktrees skipped:** none
**Left out:** none; settings read: only ./.claude/settings.json and settings.local.json; user and managed settings not read
**Token estimate:** ~380 tokens, imports included; 36 lines (target under 200)
**Lab notes:** 0 in CLAUDE.md, no LABS.md exists
**Structure:** no STRUCTURE markers

| Pillar | Score | Status |
|--------|-------|--------|
| Knowledge Compression  | 0 | Missing |
| User Preferences        | 3 | Strong  |
| Capability Declarations | 0 | Missing |
| Lab Notes               | 0 | Missing |

**Overall:** 3/12

### Recommendations
- Add the exact test and lint commands, and how to run one test file (Knowledge Compression)
- Say which tool to use for database questions and when to run the seed script (Capability Declarations)
- Start a Lab notes section so future sessions inherit lessons
```

It then shows the proposed diffs and asks before writing. It only edits files you approve:

```diff
### Update: ./CLAUDE.md
+ ## Tools
+ - Database questions: use the postgres MCP server, which points at staging
+ - Run scripts/seed.sh before the integration tests
```

## Lab notes rotation

`CLAUDE.md` is loaded into every session's context, so a long lab-notes log quietly taxes every prompt. From v0.0.2, the skill keeps the latest 10 entries in `CLAUDE.md` and archives older ones to a sibling `LABS.md`.

- Adding the 11th entry moves the oldest to the bottom of `LABS.md`.
- The section header tracks the count: ``**N older entries archived in [`LABS.md`](LABS.md).**``
- When the 11th entry triggers a move, the skill reports it: `### Rotation: oldest entry moves to LABS.md`.
- `LABS.md` is append-only and frozen. The skill does not rewrite entries already there. The one edit it allows is the removal of a secret.
- A rotation stops before an entry that holds a value that looks like a secret, until you decide what happens to it.
- Lab notes in a `CLAUDE.local.md` archive to `LABS.local.md` in the same folder, never to the shared `LABS.md`, and before each write to it the skill checks, on the path of that file, that git ignores it, adding a .gitignore line in the same diff when git does not.
- Searching history? Grep both files: `grep -n "pattern" CLAUDE.md LABS.md`

## How it compares

Claude Code comes with tools of its own for project instructions and memory. Here is how this skill compares with them, so you can tell before installing whether you need it.

| | What it does with your CLAUDE.md | Scores it | Lab notes |
|---|---|---|---|
| pvc-claude-md | Audits an existing file, proposes small diffs, writes only what you approve, captures session learnings | Yes, 4 pillars, 0 to 12 | Dated entries, latest 10 in CLAUDE.md, older ones in LABS.md |
| `/init` | Writes a first CLAUDE.md, or suggests improvements to the one you have | No | No |
| `/doctor` | Proposes trims: cuts content Claude can derive from the code, keeps pitfalls, rationale and conventions. Also checks for local `CLAUDE.md` files that duplicate checked-in ones, and offers to migrate the always-loaded guidance that remains into skills and nested `CLAUDE.md` files | No | No |
| `/doctor prompt-audit` | Reports outdated or conflicting instructions with proposed edits, and changes nothing until you ask (Claude Code v2.1.283 or later) | No | No |
| Auto memory | Leaves it alone: Claude saves its own notes from your corrections in a separate memory folder | No | No |
| Editing by hand | Whatever you write | No | If you remember |

The 4-pillar score and the lab-notes rotation are what this skill adds. Those tools work beside it: `/doctor` and `/doctor prompt-audit` for trims and conflicting rules, auto memory for notes Claude keeps for itself.

The move candidates of an audit cover part of the same ground as `/doctor`. The Claude Code docs (Skills, under Check your setup with `/doctor`) say that the checkup covers "the always-loaded guidance that remains, which Claude offers to migrate into skills and nested `CLAUDE.md` files that load on demand".

## Output rubric

Every audit report the skill produces aims to pass on:

- **Accurate scoring.** Each pillar judged against what the file contains.
- **Minimal diffs.** Additions are brief, no padding, nothing already obvious from the code.
- **Voice match.** Follows the target project's own style rules. A file with none gets plain, concrete instructions a reader can check, simple words, short sentences, and no em dashes in new content.
- **Rotation integrity.** `CLAUDE.md` keeps at most 10 lab notes, except while an entry that holds a secret waits for your decision, and the archive count stays accurate.

## Known limitations

- Token estimates are approximate, not a tokenizer count.
- Rotation assumes the `### YYYY-MM-DD: title` lab-note format. Free-form notes may not rotate cleanly.
- It edits only files you approve, so a fully unattended run still pauses for confirmation.
- Discovery starts at the repository root that git names, or at the working folder outside a git repository or when git names your home folder, a folder above it, a drive root (such as `C:\`, `/c` in Git Bash or `/mnt/c` in WSL) or the root of the file system. None of those is a project to this skill: started in one of them, it stops before any search and asks which project folder to audit. It never searches the folders above that start, and a capture or a rotation never changes a file there, though Claude Code may load instruction files from there.
- It never audits your own `~/.claude/CLAUDE.md` or a managed `CLAUDE.md` as a project file, though Claude Code may load them. Run `/context all` to see which memory files loaded.
- It scores `AGENTS.md` on the four pillars only when it finds no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the folder of `AGENTS.md` or above it. When it finds one, a request to audit `AGENTS.md` gets the audit of the `CLAUDE.md` files. When the `CLAUDE.md` does not import `AGENTS.md` and is not a link to it, the skill also says that `AGENTS.md` does not load by default and offers the `@AGENTS.md` import line.
- It never follows a link out of the project: a linked file or rules folder with a target outside the start folder is named in the report as not read. Inside a git repository it leaves out instruction files that git ignores in a subfolder, such as a virtual environment or a vendor folder. It keeps the files of the working folder, of the folders above it up to the start folder and of their `.claude` folders, and every `CLAUDE.local.md` and `LABS.local.md`, also when git ignores them. Outside a git repository, or when the repository root is your home folder or another folder that is no project, it cannot tell ignored files apart. It reads `claudeMdExcludes` only from the `.claude/settings.json` and `.claude/settings.local.json` of the start folder, never from your user settings or managed settings, and the report names the settings files it read.
- In a session started in a subfolder, Claude Code can ask for permission before it reads files above the working folder.
- The secrets check reads for values that look like a key, a token, a password or a connection string. It is no secret scanner: a report with no flag does not prove that a file is clean.
- Made for Claude Code. A claude.ai upload and the Skills API do not accept the name, since it holds the reserved word `claude`.

## Changelog

- **v0.0.22 (2026-12-03).** Fixed what a check against the Claude Code docs of that day found. Inside a git repository the audit searches from the repository root, so a session started in a subfolder also audits the root file. No route, a capture and a rotation included, takes a file above the start of that search, the user file `~/.claude/CLAUDE.md` or a managed file for a project file. Started in your home folder, a folder above it, a drive root or the root of the file system, the audit stops before any search and asks which project folder to audit. A session that runs inside a worktree under `.claude/worktrees/` audits that worktree, and only the worktrees below it are skipped. The report names a value that looks like a secret by file and line without quoting it, and it lists move candidates: a procedure for a skill, a rule for one part of the code for a rule file with `paths`, one person's preference for `CLAUDE.local.md`. A bare list of skill or MCP server names still counts against Capability Declarations, and a line that says when to use which one is kept, since the skill listing can drop descriptions. On `AGENTS.md`, the skill says what Claude Code reads by default and asks you to confirm it with `/memory`. The git checks before a write to `CLAUDE.local.md` or `LABS.local.md` run on the path of that file, so a session started in a subfolder checks the right file. Lab notes in a `CLAUDE.local.md` archive to `LABS.local.md`, and the text on `AGENTS.md` and on the lab notes setup moved to reference files. The shapes of the audit report, the update and the rotation note moved to `references/report-shapes.md`. The search command of Step 1, what its lines print and its Glob and Grep form moved to the new `references/discovery.md`, and the Glob and Grep form is now used only in a session with no Bash. The search finds a `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or rule file that is a link, reads the rule files of a linked rules folder when its target lies inside the project, and names a link that leads out of the project as not read. The audit leaves out and names in its report an instruction file that git ignores in a subfolder, such as one in a virtual environment, and a file that the project's `claudeMdExcludes` setting leaves out. The files of the working folder, of the folders above it and of their `.claude` folders stay in when git ignores them, and so does every `CLAUDE.local.md` and `LABS.local.md`. The report names the settings files that were read. This README no longer says that the skill fixes stale context: it names `/doctor prompt-audit` as the tool for lines that name missing files or commands and for instruction files that contradict each other.
- **v0.0.21 (2026-12-03).** A closing note in the old repository says that later versions are released in this repo. No change to the skill.
- **v0.0.20 (2026-11-27).** The same skill text as v0.0.18. Version 0.0.19 added a look at the folders above the working folder, and a last check showed that it could take the user file `~/.claude/CLAUDE.md` for a project file. Those changes were taken back before the public release.
- **v0.0.18 (2026-11-27).** Fixed what a second check against the Claude Code docs found. A secret such as an API key, a token, a password or a connection string never goes into any instruction file, `CLAUDE.local.md` included: the skill names the environment variable or the secret store instead. Only machine paths and client names may move to `CLAUDE.local.md`. The audit report has a list of removal candidates, and Step 4 shows a removal as a minus line. Discovery also reads the rule files under `.claude/rules/`, so a rule kept there counts for its pillar and gets no duplicate in CLAUDE.md. A checkout under `.claude/worktrees/` is skipped and named in the report.
- **v0.0.17 (2026-11-27).** The workflow now picks one of three routes from the request. An audit request runs all five steps. A request to capture what a session learned goes to the capture steps, with no scores and no audit report. A request to rotate lab notes runs only the rotation, shows the move as a diff first and writes after approval. Before this version, a capture or a rotation request got a full audit first.
- **v0.0.16 (2026-11-25).** The lab-notes prompt the skill proposes is now a visible line under the heading, and a rotation keeps that line under the section header. The line also tells every session to leave secrets, machine paths and client names out of a lab note. Claude Code strips block-level HTML comments from a CLAUDE.md when it loads the file, so the old comment did not reach Claude through the loaded file. The audit now reads each CLAUDE.md from disk, offers the visible form where it finds an instruction inside a comment, and leaves the STRUCTURE markers as they are. The report gives the token estimate with imports included, and the line count against the target of under 200 lines. Knowledge Compression rewards what Claude cannot work out from the repo, such as the exact test, typecheck and lint commands, gotchas and decisions. The audit never lists a STRUCTURE block as a removal candidate, and the block never raises that score. Capability Declarations rewards which tool to prefer and when, and a plain list of skills or MCP servers counts against it, since Claude already sees them. A CLAUDE.md with no style rules gets plain, concrete instructions a reader can check, simple words, short sentences, and no em dashes in new content. The description no longer claims project context, project memory or system prompts, and it names its limits: pvc-end-set closes a work set and `/init` writes a first CLAUDE.md. Discovery also finds `AGENTS.md`. With `AGENTS.md` and no CLAUDE.md, the skill says that Claude Code already reads `AGENTS.md`, offers to audit it on the same four pillars, and offers a new CLAUDE.md only with the import of `AGENTS.md` as its first line. When both exist and the CLAUDE.md does not import `AGENTS.md`, it notes that `AGENTS.md` does not load by default and offers the import line. Before a first CLAUDE.md or CLAUDE.local.md in a project that relies on `AGENTS.md`, the skill warns, and offers an `@AGENTS.md` import line for a new CLAUDE.md or the Project instructions setting for a CLAUDE.local.md alone. The structure sync steps moved to `references/structure-sync.md`, read only when a CLAUDE.md holds a `STRUCTURE:BEGIN` marker, and SKILL.md drops the sections that repeat its description and rules. The steps say to use the Glob and Grep tools where Claude has them, the default on Windows, and to search one file name at a time with Glob, which returns at most 100 files. The lab-notes header no longer writes a skill version into your CLAUDE.md, and the version moved into the frontmatter. The README compares the skill with `/init`, `/doctor`, `/doctor prompt-audit` and auto memory, says a new skill folder shows up in the running session, and says the `name` field sets the command.
- **v0.0.15 (2026-11-24).** SKILL.md drops its `allowed-tools` line, which let the skill write files and run shell commands with no prompt. Claude Code now asks first, by the rules of your own settings. Before the first write to `CLAUDE.local.md`, the skill checks that git ignores the file. When git does not, it adds the file to `.gitignore`, and it keeps private detail out of the file when git tracks it already. The lab-notes count now uses `grep -Ec`: plain grep read the pattern wrong and counted zero. A rotation moves every entry past the latest 10 and raises the header count by the number moved. Discovery finds every CLAUDE.md, LABS.md and CLAUDE.local.md with no cap of 20, and skips `node_modules` and `.git`. The structure listing tells files from folders and handles a root with no folders. `LABS.md` sits in the same folder as its CLAUDE.md, also when that CLAUDE.md is in a subfolder.
- **v0.0.14 (2026-11-21).** Moved into the pvc-stack repo and relicensed under MIT. One `LICENSE` file at the root of the repo covers every skill, so the skill folder carries no license files of its own. Install is now a copy of the folder `.claude/skills/pvc-claude-md`. No change to what the skill does.
- **v0.0.8 to v0.0.13 (2026-09).** README artwork and banner, install notes, and two wording fixes in the skill text: the score label for 1 reads "weak" in the scale text to match the audit report, and the lab-notes header string is quoted the same way everywhere.
- **v0.0.7 (2026-09-01).** First public release. Also: the personal memory file is now named correctly as `CLAUDE.local.md`, session learnings get a strip-private-detail rule, a STRUCTURE block no longer raises the Pillar 1 score, and the LABS.md header template is literal text.
- **v0.0.6 (2026-07-24).** Claude 5 era scoring for Pillar 1. Knowledge Compression now rewards non-obvious knowledge only: facts Claude discovers by exploring the repo count against the score and get flagged as removal candidates in the audit.
- **v0.0.5 (2026-07-11).** Structure sync now follows the block's home folder. Step folders can live inside a dotfolder (for example `.pipeline/`): the listing step reads the block to find where the folders live instead of always listing the project root.
- **v0.0.4 (2026-07-11).** Project structure sync. When CLAUDE.md carries a `STRUCTURE:BEGIN`/`STRUCTURE:END` block, each run checks it against the real folder listing, regenerates it on drift, and flags mismatches in the linked diagrams file. New `Structure:` line in the audit report.
- **v0.0.3 (2026-06-05).** Release packaging. README rewritten to the Standard Readme spec with all four install paths, a usage output sample, a comparison table, and known limitations.
- **v0.0.2 (2026-05-22).** Lab notes rotation. `CLAUDE.md` keeps the latest 10; older entries archive to `LABS.md`. New triggers: "rotate lab notes", "compact lab notes", "archive old lab notes".
- **v0.0.1 (2026-05-19).** Initial release. 4-pillar audit, targeted improvement, session-learning capture.

## License

MIT. One license covers the whole pvc-stack repo: see the `LICENSE` file at the root of https://github.com/pglbiscuite/pvc-stack.

Claude and Claude Code are trademarks of Anthropic. This project is independent. It is not affiliated with, endorsed by, or sponsored by Anthropic.
