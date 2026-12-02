# pvc-skill-developer

A skill for Claude Code that builds and repairs skills. Version 0.1.3. An independent project, not made or endorsed by Anthropic.

## What it does

- Checks whether the job needs a skill at all, or a hook, a CLAUDE.md rule, a subagent or an MCP server, and pairs a skill with a hook when something must happen every time.
- Has Claude list the hard cases of the job before writing: empty and huge inputs, second runs, wrong states, other operating systems, runs that check nothing.
- Writes descriptions that load the skill at the right moments, as quoted YAML that no `#` or `:` can cut.
- Keeps the built skill's body to what Claude needs while the skill runs, with no tool grants it does not need.
- Keeps keys, tokens, passwords, machine paths and client names out of the files it writes, and has the built skill say at each step that saves or sends what never goes in.
- Tests the result with a fresh agent and a few trigger requests, then runs the bundled validator.
- Installs into the project's `.claude/skills/`, or stages the folder and gives the install command in bash and in PowerShell.
- Repairs a skill that never triggers, triggers too often or fails when it runs.

## What it does not do

- Run benchmark loops over many test cases.
- Upload skills to claude.ai or publish plugins.
- Write mods, the plugins that change Claude Code's own interface.
- Write license files.
- Edit settings or hooks when no skill is involved.
- Install packages.

## Install

**From the pvc-stack repo:** clone `https://github.com/pglbiscuite/pvc-stack`, then copy the folder `.claude/skills/pvc-skill-developer` into a project. Keep the folder name `pvc-skill-developer`, the same as the name in SKILL.md. In the commands below, replace `path/to` with the folder that holds your copy, such as `pvc-stack/.claude/skills`.

```bash
mkdir -p .claude/skills && cp -r path/to/pvc-skill-developer .claude/skills/
```

```powershell
New-Item -ItemType Directory -Force .claude\skills | Out-Null; Copy-Item -Recurse path\to\pvc-skill-developer .claude\skills\
```

For every project on your machine, copy it into `~/.claude/skills/` (PowerShell: `$HOME\.claude\skills\`) instead. Claude Code picks up the new skill in the running session; if it does not show, run `/reload-skills`.

To update an older copy, replace the folder: move the old one aside, copy the new one in, then delete the old one. A copy over the old folder would keep the reference files of version 1.

## Use

Ask in plain words:

- "Create a skill that checks our locale files for missing translation keys."
- "Turn the release steps we went through into a skill."
- "My invoice-summary skill never loads when I paste invoices. Fix it."
- "Make a skill that regenerates the API client every time openapi.yaml changes." (This gets a hook, with a small skill next to it.)

Or type `/pvc-skill-developer` with what you need.

## The validator

`scripts/validate_skill.py` checks a skill folder. It needs Python 3.9 or later and nothing else; it uses PyYAML when it is there. Use `python` where `python3` is not found. From a project where the skill is installed:

```bash
python3 .claude/skills/pvc-skill-developer/scripts/validate_skill.py path/to/skill    # one skill
python3 .claude/skills/pvc-skill-developer/scripts/validate_skill.py .claude/skills   # every skill there
python3 .claude/skills/pvc-skill-developer/scripts/validate_skill.py path/to/skill --json
python3 .claude/skills/pvc-skill-developer/scripts/validate_skill.py --selftest
```

It reports errors (the skill does not load, trigger or run as written, or breaks a hard limit of the open standard) and warnings (it works, but costs context, grants too much, fails outside Claude Code or outside a plugin, takes a name Claude Code uses, or saves or sends content with no line that keeps secrets out), and prints the description the way a YAML reader takes it. `--json` gives the same report with text outside ASCII escaped. Exit codes: 0 no error, 1 errors, 2 a wrong call.

## Files

- `SKILL.md`: the steps Claude follows.
- `scripts/validate_skill.py`: the validator.
- `references/frontmatter.md`: every frontmatter field, the placeholders, the launch line for a bundled script and injected commands.
- `references/right-feature.md`: skill, CLAUDE.md, hook, subagent, MCP server or plugin, and the hook facts.
- `references/troubleshooting.md`: why a skill does not trigger, load or run, and the checks Claude Code offers.
- `references/sharing.md`: where skills live and who gets them.
- `references/secrets.md`: what stays out of a skill's files and output, the files Claude Code loads into sessions, and scripts that handle a secret.
- `references/install.md`: how to stage a finished skill when a write into `.claude/` is refused, with a hook, or over an old folder.
- `references/sources.md`: credits and where the ideas came from.

## Credits

Its facts come from the Claude Code docs and the Agent Skills standard at agentskills.io. Some ideas come from Anthropic's skill-creator and Anthropic's course videos on skills. See `references/sources.md` for the sources, their licenses and which ideas came from where. pvc-skill-developer is an independent project; Anthropic did not make or endorse it.

## Changelog

- 0.1.3 (2026-12-02): The validator warns when a skill takes a name Claude Code uses: a bundled skill, a built-in command, `verify` or `simplify`, or `ship`, `ship-local` or `steward`. A path with a plugin variable, in a skill with no plugin manifest, is now a warning and no longer an error, and the `:*` form of a rule gets no warning any more. SKILL.md is about 700 characters shorter, mostly because the staging commands moved to the new references/install.md, and most low points of the facts check of 2026-12-02 are closed. The description and step 1 now send a request for a mod, a plugin that changes Claude Code's own interface, to the built-in plugin-authoring skill.
- 0.1.2 (2026-12-02): Checked against the Claude Code docs of 2026-12-02. The one rule for files that shell commands change goes into a CLAUDE.md line, since the skill listing can drop a description. Step 2 checks a new name against the names Claude Code uses: bundled skills, built-in commands, `verify` and `simplify`, and `ship`, `ship-local` and `steward`. The hook facts name `onFailure`, failed hooks on Windows without Git Bash, the worktree hooks, JSON with another exit code, the `SessionEnd` budget and a script path built from the project folder. The troubleshooting line for the permission error of an injected command names each cause, and the quoted pre-approval rule follows the skills page. The example path in the YAML table and in the validator's self test is now `C:\Uploads\docs`. SKILL.md carries its version in `metadata`.
- 0.1.1 (2026-11-27): The skills it builds keep secrets where they belong. Every file it writes holds no key, token, password or connection string and no machine path or client name, and each step of the new skill that saves or sends content says in one sentence what never goes in. Scripts read a secret from an environment variable and never print it. The validator warns when a skill saves or sends content and no line keeps secrets out, and the new references/secrets.md holds the long version.
- 0.1.0 (2026-11-25): Version 2, rebuilt on 2026-11-25 from a copy check, a fact check and an A/B test of version 1. SKILL.md is cut from 527 lines to under 200. The bundled validator is new. Four new reference files and a sources file replace the five old references.

## License

MIT. One license covers the whole pvc-stack repo: see the `LICENSE` file at the root of https://github.com/pglbiscuite/pvc-stack.
