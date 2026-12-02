# Choosing the feature

Facts from the Claude Code docs (features overview, skills, subagents, plugins, hooks guide and hooks reference), as of 2026-12-02.

| Need | Feature | Where it lives |
| - | - | - |
| A fact or rule every session must see, never a secret: CLAUDE.md names the variable that holds it | CLAUDE.md | The project root, `~/.claude/CLAUDE.md`, or a subfolder, which loads when Claude works there |
| Rules for some files or folders only | A rule file with `paths` | `.claude/rules/` |
| Something that must happen every time, with no one asking | Hook | `.claude/settings.json`, `.claude/settings.local.json` or `~/.claude/settings.json` |
| Steps, knowledge or a workflow needed on some tasks | Skill | `.claude/skills/<name>/SKILL.md` |
| A slash command | Skill, with `disable-model-invocation: true` when only the user may start it | `.claude/skills/<name>/SKILL.md` |
| Work that reads a lot and should return only a summary | Subagent | `.claude/agents/<name>.md` |
| Tools or data from outside, such as a database or a chat service | MCP server | The MCP configuration |
| The same setup in several repositories, or for other people | Plugin | A folder with `skills/`, `agents/` and `hooks/`, usually with the manifest `.claude-plugin/plugin.json` beside them, which is optional |
| A pane, or a command that changes Claude Code's own interface | Mod: a plugin with a hooks module of JavaScript functions. The built-in `/plugin-authoring` skill writes mods (Claude Code v2.1.287 or later), and this skill does not | A plugin folder that holds a hooks module |
| A tone or format for every reply | Output style | The output style settings |

Old files in `.claude/commands/` still work, and Claude can invoke them on its own unless they set `disable-model-invocation: true`. Write new commands as skills.

## Why a skill cannot promise "every time"

CLAUDE.md and a skill are both text that Claude follows with judgment: Claude may skip a line, and after compaction it may keep only the start of a skill. Claude Code runs a hook at its event whatever Claude does. So a rule that may never be skipped goes into a hook, and the parts that need reasoning stay in a skill.

## How they combine

- Hook and skill: the hook does the fixed part on every event, such as regenerating a client after each edit of `openapi.yaml`, and the skill tells Claude how to act on what the hook reports. Put the one rule Claude needs for what the hook misses into one line of the CLAUDE.md at the project root, which loads at the start of every session and stays in every request. A skill's description is no safe place for that rule. When the skill listing is over its budget, Claude Code drops descriptions, starting with the skills invoked least, and a skill kept only for its description is rarely invoked. `disable-model-invocation: true` and a `skillOverrides` entry of `name-only`, `user-invocable-only` or `off` keep a description out of Claude's context as well.
- Skill and MCP server: the server reaches the ticket tracker; the skill says which fields a bug report needs and which labels to set.
- Skill and subagent: `context: fork` hands a skill to a subagent that starts without the conversation. A subagent's `skills` field loads the named skills in full when it starts; built-in agents preload none. A subagent that has the Skill tool can still find and start project, personal and plugin skills, so leave Skill out of its tools to stop that.
- CLAUDE.md and skill: CLAUDE.md holds the rule in one line, and the skill holds the long version that loads only when needed.

## When the build includes a hook

These are the points builds got wrong. For the rest, use a settings or hooks skill when the session lists one, and the hooks guide and reference at https://code.claude.com/docs/en/hooks-guide and https://code.claude.com/docs/en/hooks.

- Put the hook in `.claude/settings.json` to share it, or in `.claude/settings.local.json` to keep it local. When the file has a `hooks` block already, add the new event beside the ones in it and keep the rest.
- A `PostToolUse` hook with the matcher `Edit|Write` runs after those tools only; a file that a shell command rewrites does not trigger it. To cover shell edits as well, a `PostToolUse` hook with no matcher runs after every tool, and its script can find the changed files itself, for example with `git status --porcelain`.
- A `FileChanged` hook runs when a watched file changes, whatever changed it. It watches only the file names its matcher lists, as literal names in the working directory, plus paths that a hook returns in `watchPaths`. Globs do not work there, so it cannot watch every file of a project.
- Keep the hook's script outside the skill folder, for example in `.claude/hooks/`, so that removing the skill does not break the hook.
- Pick a form that runs on every machine of the project, and say in the hand-over which one you chose. With `args`, Claude Code starts the program directly, with no shell, and passes each argument unchanged; the docs prefer this form when the command holds a path placeholder such as `${CLAUDE_PROJECT_DIR}`. On Windows it needs a real executable such as `python.exe`; a `.cmd` or `.bat` shim needs the shell form. Without `args`, a shell runs the command: `sh -c` on macOS or Linux, Git Bash on Windows, and PowerShell on a Windows machine that lacks Git Bash.
- Build the script's path from `${CLAUDE_PROJECT_DIR}`, never as a relative path. A hook runs in the session's current folder, and that folder can move when Claude runs `cd`. A relative path such as `.claude/hooks/check.py` then points at nothing, and the hook fails. With `args`, the path is one argument and needs no quotes: `"command": "python", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/check.py"]`. In the shell form, put the path in double quotes and keep the interpreter in front of it: `"command": "python \"${CLAUDE_PROJECT_DIR}/.claude/hooks/check.py\""`. That command works in all three shells: `sh` and Git Bash resolve the placeholder, and Claude Code rewrites it to `${env:CLAUDE_PROJECT_DIR}` for PowerShell, which fills it in inside double quotes but not inside single quotes. A command that is only a quoted path starts no program in PowerShell, which prints quoted strings and does not run them. Name an interpreter that every machine of the project has.
- Leave out `"shell": "bash"` unless the command needs bash: without the field, Claude Code uses PowerShell on Windows without Git Bash.
- In a PowerShell command, write `${CLAUDE_PROJECT_DIR}` or `$env:CLAUDE_PROJECT_DIR`. The bare `$CLAUDE_PROJECT_DIR` resolves to nothing there.
- Before the hand-over, run the hook's script once with sample JSON on stdin, started the way the hook starts it.
- To tell Claude something after a tool ran, print JSON with `hookSpecificOutput.additionalContext`. Plain output of a hook that exits 0 reaches Claude only on a few events, such as `UserPromptSubmit` and `SessionStart`.
- A hook script's exit codes follow the hooks reference, which differs from a checker's 0, 1 and 2. 0 is success. 2 blocks the action or shows stderr to Claude, depending on the event; on some events, such as `FileChanged` and `SessionStart`, only the user sees it. A `PostToolUse` hook cannot undo the tool call. Any other code is a non-blocking error, and the action goes ahead, with four exceptions:
  - A hook whose failure blocks the action: `"onFailure": "block"` on a `command`, `http` or `mcp_tool` hook makes a failure do what exit code 2 does on that event, and on `PermissionRequest` it denies the request. For a command hook, a failure is a hook that cannot start, an exit code other than 0 or 2, a timeout, or JSON output that does not parse or fails validation. The field needs Claude Code 2.1.295 or later, and 2.1.328 or later on an `mcp_tool` hook. It has no effect on `Stop`, `SubagentStop`, `TaskCompleted` and `TeammateIdle` hooks, or on a hook that sets `async` or `asyncRewake`. Set it on a guard hook, since without it a crashing script or a missing interpreter lets every action through. A wrong script path can do the opposite: Python exits 2 when it cannot open the script, and exit 2 blocks a `PreToolUse` call.
  - Windows without Git Bash: a shell-form command hook on `PreToolUse`, `PermissionRequest` or `PreSkillShellCommand` that fails or times out with `onFailure` unset can block the action. Any exit code other than 0 or 2 counts as a failure there, even when the hook prints JSON that does not deny the call. `"onFailure": "continue"` lets the call go ahead when the hook fails.
  - The worktree hooks: any exit code other than 0 from a `WorktreeCreate` hook makes the worktree creation fail, whatever its JSON says, and from a `WorktreeRemove` hook it makes the removal fail if the folder still exists afterward.
  - JSON on stdout: on an event such as `PreToolUse`, when a hook exits with a code other than 0 or 2 and prints a JSON object that passes validation, Claude Code ignores the exit code, and the fields alone decide. For a hook whose failure blocks the action, that run counts as a failure, so exit 0 to return a JSON decision.
- A hook script run as a file needs the execute bit on macOS and Linux.
- A command hook times out after 600 seconds on most events and after 30 on `UserPromptSubmit`, unless it sets `timeout` in seconds. `SessionEnd` hooks get far less: together they share a budget of 1.5 seconds on exit, on `/clear` and on a switch with the interactive `/resume`. Give a hook that saves on exit its own `timeout`: Claude Code raises the budget to the highest per-hook `timeout` in the settings files, up to 60 seconds, and a hook without its own `timeout` keeps 1.5 seconds. A `timeout` on a plugin's hook does not raise the budget. The `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS` environment variable sets the budget in milliseconds.
- Claude Code's file watcher normally picks up hook edits in settings files; if a change does not show after a few seconds, start a new session. `/hooks` lists the configured hooks and is read-only. No single hook can be switched off: `disableAllHooks` stops them all, though hooks from managed settings keep running unless the managed settings set it.
