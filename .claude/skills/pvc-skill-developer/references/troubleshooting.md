# Troubleshooting a skill

Facts from the Claude Code docs, as of 2026-12-02. The grouping into a skill that does not trigger, does not load, loses to another or fails while it runs follows Anthropic's "Troubleshooting skills" video. Run the validator first: it finds the file, frontmatter, name, description and link faults in one pass. Faults often stack, so check every group that fits.

## It does not trigger

- The frontmatter is not read. `---` must be line 1, and the YAML must parse. Without a readable frontmatter the skill keeps no fields: `/name` still runs it, but Claude has no description to match. The validator uses a strict YAML reader. Where the session allows it, `claude plugin validate .claude/skills` shows whether Claude Code itself reads the frontmatter: it lists the SKILL.md files whose frontmatter does not parse (Claude Code 2.1.233 or later). You can also start `claude --debug` and read the parse error.
- The description does not name the job in the user's words, or covers the same requests as a neighbour skill. Claude then loads the other skill, or none.
- The request is a simple one-step task. Test with requests where the skill helps.
- `disable-model-invocation: true` keeps the description out of Claude's context.
- A `skillOverrides` entry in the settings hides the skill or lists it by name only. The `/skills` menu writes these entries to `.claude/settings.local.json`.
- The skill listing went over its budget. With many skills installed, Claude Code drops the descriptions of the least-used ones. `/doctor` estimates how much context the listing takes, the Skills row of `/context` shows its size, and `--debug` logs a warning. Shorten descriptions, put the main use first, or turn unused skills off.
- `paths` is set, and the files Claude works on are outside the folder the patterns are relative to.
- The skill sits in a `.claude/skills/` below the folder where the session started. It loads only once Claude opens or changes a file inside that folder.
- Claude Code refused the name. When `/name` is not recognized either, start `claude --debug` and search the log for `[names]`.

## It triggers too often

Make the description name the job and its boundary, and drop catch-all lines such as "use whenever you edit files". When the skill should run only when typed, add `disable-model-invocation: true`.

## It does not load or is not found

- The file must be named exactly `SKILL.md`, inside its own folder: `.claude/skills/<name>/SKILL.md` for a project, `~/.claude/skills/<name>/SKILL.md` for one person. A release folder unpacked inside the skill folder puts SKILL.md one level too deep.
- A new skill does not show: run `/reload-skills`. Claude Code picks up skill edits in the running session, except in bare mode.
- Outside a plugin, a skill does not load in three cases: its folder is called `synced`, its folder or `name` is `anthropic-skills` or starts with `anthropic-skills:`, or its folder name holds refused characters. A frontmatter `name` with such characters does not stop the skill from loading, but the `/` menu does not show the `name` value, and typing it does not run the skill.
- Cowork and cloud sessions never read `~/.claude/skills/` on your computer. For Cowork, enable the skill for the claude.ai account. For cloud sessions, enable it there or commit it to the repository.
- In a git worktree, Claude Code looks for project skills up to the worktree root. Since 2.1.277 it loads the main checkout's skills when the worktree has no `.claude/skills/`.
- Personal skills that vanished may be in `~/.claude/skills/.trash/`.

## Another skill wins

- Same name: an enterprise skill wins over a personal one, which wins over a project one. A skill wins over a file of the same name in `.claude/commands/`. A skill of yours replaces a bundled skill of that name, unless Claude Code reserves the name. In a local terminal session it also replaces a built-in command of that name. Their aliases still run the bundled skill or the built-in command.
- Where `/ship` is available, Claude Code does not load a skill or command of yours named `ship`, `ship-local` or `steward`, and the bundled `/ship` or `/steward` runs instead.
- A skill named `verify` or `simplify`: in Claude Code 2.1.286 or later, the built-in commit instructions tell Claude to run it right before each commit, except for changes to docs or tests. Three things must be true when the session starts: the skill loads from the enterprise, personal or project location, Claude can invoke it, and the `includeGitInstructions` setting is not turned off. A `.claude/commands/` file of that name counts too. Bundled skills, plugin skills and skills from a claude.ai account do not count.
- The commands reference at https://code.claude.com/docs/en/commands lists the built-in commands and the bundled skills. When a new name matches one of them, choose another name unless the user wants the effect. The validator warns on these names and on `verify`, `simplify`, `ship`, `ship-local` and `steward`. Its list is from 2026-12-02, so check a newer name against that page.
- Plugin skills load as `/plugin-name:skill-name`, so they never clash. A skill from an added directory runs under a prefixed name when its name is taken. A skill synced from claude.ai loses its short name to any other command of that name.
- Same job, different names: compare the descriptions side by side and give each its own scope and boundary.

## It fails while it runs

- `Shell command failed for pattern "..."`: an injected command failed, and the whole invocation stopped. Have Claude run the command instead. Under bash, a script that reports findings with exit code 1 needs `|| true` after it; that is bash syntax, so for a skill that may run under PowerShell, give the script a flag that makes it exit 0.
- `Shell command permission check failed for pattern "..."`: the permission check did not allow an injected command. A deny rule matched it, or the command needs approval: an ask rule matched it, or no rule allows it. Outside auto mode, a command that needs approval stops the invocation. In auto mode it does so in two cases only: a forked skill that sets `agent`, and a session where Claude lacks the shell tool that runs injected commands. Have Claude run the command instead, or, when no rule matches it, add one `allowed-tools` rule for that exact command.
- `requires bash` and `Git Bash was not found`: the skill sets `shell: bash` on Windows without Git Bash. Remove the field, or install Git for Windows.
- A script is not found: a relative path broke after a `cd`. Use `${CLAUDE_SKILL_DIR}`. `${CLAUDE_PLUGIN_ROOT}` stays as written outside plugin skills.
- A command asks for permission although `allowed-tools` lists it: check that the rule and the command are the same text, quotes included, and whether Claude ran it through the PowerShell tool, which a `Bash` rule does not cover. An organization setting can also turn the field off for project and personal skills, and `/status` lists the skills whose grant was ignored. Where the closest repository at or above the working directory looks bare, a Bash command that holds `git`, or that Claude Code cannot parse, loses the grant too.
- Claude drops a rule partway through: a rule that may never be skipped belongs in a hook. Guidance that fades needs wording that covers the whole task. After compaction, invoke the skill again. Keep the key rules in the first lines of the body.
- A `context: fork` skill returns nothing useful: it holds guidelines but no task. Forked skills need explicit steps.

## Checks Claude Code offers

| Check | What it shows |
| - | - |
| Ask "What skills are available?" | Whether Claude sees the skill and its description |
| `/skills` | The loaded skills, synced ones included, and their visibility |
| `/reload-skills` | Loads a new skill that did not show |
| `/context` | The size of the skill listing after its budget |
| `/doctor` | How much context the listing takes, and which skills take the most |
| `/skill-doctor` | What each skill costs and how often it is used (2.1.252 or later) |
| `/status` | Managed settings, and skills whose `allowed-tools` was ignored |
| `/hooks` | The configured hooks, read-only |
| `claude --debug` | Parse errors, refused names (`[names]`) and listing warnings in the debug log |
| `claude plugin validate .claude/skills` | SKILL.md files whose frontmatter does not parse |
