# Where skills live and who gets them

Facts from the Claude Code skills and plugins pages, as of 2026-11-25, and from the commands page, as of 2026-12-02.

| Place | Path | Who sees it |
| - | - | - |
| Project | `.claude/skills/<name>/SKILL.md` | Anyone who works in the repository, once the folder is committed |
| Nested | `<subfolder>/.claude/skills/<name>/SKILL.md` | Sessions that start in that subfolder or below it; a session that starts higher up gets it after Claude touches a file there |
| Personal | `~/.claude/skills/<name>/SKILL.md` | You, in every project on this computer; never in Cowork or cloud sessions |
| Added directory | `.claude/skills/` in a folder passed with `--add-dir` | The session that added the folder |
| Plugin | `<plugin>/skills/<name>/SKILL.md` | Every session that has the plugin enabled, as `/plugin-name:skill-name` |
| Enterprise | `.claude/skills/<name>/SKILL.md` in the managed settings directory, such as `/etc/claude-code/.claude/skills/<name>/` on Linux | Everyone on a machine the organization manages |
| claude.ai account | The skills enabled on the account | Sessions signed in to that account, in Cowork, in the cloud or in a terminal |

A session also gets the project skills of every folder between its starting folder and the repository root, so one started in `services/billing/` still loads the skills at the root.

## When names collide

An enterprise skill wins over a personal one, which wins over a project one. Plugin skills carry the plugin's name in front, so they load beside a skill of the same name. Pick a name that says what the skill does, and look for it in `~/.claude/skills/` and in the project's `.claude/skills/` before you build.

## Sharing with a team

- Commit `.claude/skills/<name>/` to the repository. Each teammate's copy follows the repository, and Claude Code picks up skill edits in a running session.
- Review the `allowed-tools` line of every skill that comes with a repository. Claude Code applies it even in a `-p` run inside a folder that was never trusted.
- For cloud sessions, a skill committed to the repository works; one in `~/.claude/skills/` does not.

## Sharing beyond one repository

- A plugin packs skills, subagents, hooks and MCP servers into one unit. Its manifest is `.claude-plugin/plugin.json`, and its `skills/` folder sits at the plugin root, beside the `.claude-plugin/` folder.
- To try a plugin during development, point `--plugin-dir` at its folder.
- An installed plugin is enabled at user, project or local scope. Each skill Claude can invoke from an enabled plugin puts its name and description in context on every turn.
- After a plugin changes, `/reload-plugins` loads the new state. When the reload would change the loaded MCP tools, the command warns and skips: run `/reload-plugins --force` then. `skillOverrides` does not reach plugin skills: manage them through `/plugin`.
- Give a personal or project skill folder its own `.claude-plugin/plugin.json` and it may load as the plugin `<name>@skills-dir`, with room for agents, hooks and MCP servers of its own. For a folder inside a project, the workspace trust dialog must be accepted first, and an administrator can block skills-directory plugins altogether.

## Uploads outside Claude Code

Uploads to claude.ai, the Skills API and the `package_skill.py` packager take only six frontmatter fields: `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`. A skill meant for those places keeps to them, and its name holds neither `anthropic` nor `claude`. Skills synced from claude.ai into `~/.claude/skills/synced/` are downloads: an edit there is never uploaded, and the next sync can overwrite it.

## Removing a skill

Delete its folder. Claude Code drops a personal or project skill from `/skills` in the running session. To keep the skill and allow only typed use, set `disable-model-invocation: true`.
