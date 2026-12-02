# Frontmatter fields

Facts from the Claude Code skills page as of 2026-12-02, and from the Agent Skills specification as of 2026-11-27. This file is read with the Read tool, so the placeholders below appear as written.

Put the opening `---` on the first line of SKILL.md; anywhere else, Claude Code reads the whole file as content. YAML that does not parse costs every field: `/name` still runs the skill, and Claude cannot match its description. Claude Code needs no field; the open standard requires `name` and `description`. A field name Claude Code does not know is dropped with no warning, so `allowed_tools` with an underscore does nothing. A boolean field takes `true` or `false`; `yes`, `no`, `on`, `off`, `1` and `0` work too, in upper or lower case.

## The fields, by the decision they serve

| Field | What it does | Set it when | Open standard |
| - | - | - | - |
| `name` | Sets the `/name` command. Without it, the folder name is the command. | Always, equal to the folder name. | Yes, required |
| `description` | Says what the skill does and when it applies; Claude chooses skills by it. Without it, Claude Code uses the first non-empty line of the content. | Always. | Yes, required |
| `when_to_use` | Extra trigger text, shown after the description in the listing. | A skill that stays in Claude Code and needs more trigger phrasings. | No |
| `disable-model-invocation` | With `true`, only `/name` starts the skill. Its description leaves Claude's context, and no subagent can preload it. | The user picks the moment: the skill publishes, sends, deploys, commits, pushes or deletes. | No |
| `user-invocable` | With `false`, the skill leaves the `/` menu and typing `/name` does not run it. Claude can still start it. | Knowledge Claude applies on its own, such as the house rules for database migrations. | No |
| `allowed-tools` | Pre-approves the listed tools for the turn that invokes the skill; the grant ends at the next user message. Restricts nothing. A string split by spaces or commas, or a YAML list. | One narrow rule for a command that must run with no prompt. | Yes, experimental, space-separated |
| `disallowed-tools` | Removes tools while the skill is active, until the next user message. | Work that must finish without a question to the user, such as a nightly report. | No |
| `argument-hint` | Text shown in autocomplete after the command. Write it in quotes, as in `argument-hint: "[locale]"`: without them YAML reads the brackets as a list. | The skill takes arguments. | No |
| `arguments` | Names the positional arguments, so the body can use `$name`. A space-separated string or a YAML list. | Two or more arguments, each with its own meaning. | No |
| `model` | Picks the model for the turn when the user types `/name`. When Claude starts the skill, the session keeps its model. | Rarely. | No |
| `effort` | Sets the effort level for the rest of the turn. | Rarely. | No |
| `context` | `fork` hands the body to a subagent as its task; that subagent does not see the conversation. | A self-contained job with explicit steps. | No |
| `agent` | The subagent for a `context: fork` skill: `Explore`, `Plan`, `general-purpose` (used when the field is missing) or one of yours. | With `context: fork`. | No |
| `background` | With `context: fork`, `false` makes the turn wait for the subagent's result. | With `context: fork`, when the next step needs the result. | No |
| `hooks` | Registers hooks when the skill is invoked; they stay on until the session ends. | A check that matters only once the skill has run. | No |
| `paths` | Glob patterns; the skill activates only for matching files. | A skill for some files only. | No |
| `shell` | `bash` (the default) or `powershell`, for injected commands. | Injected commands written for PowerShell. | No |
| `metadata` | Your own key-value map. Claude Code ignores it and discards a value that is not a map. | Catalog or version data for your own tools. | Yes |
| `license` | The skill's license. Claude Code accepts it and does nothing with it. | A shared skill. | Yes |
| `compatibility` | What the skill needs to run, up to 500 characters. Claude Code accepts it and does nothing with it. | The skill needs a program or network access. | Yes |

## Name and description rules

- `name`: 1 to 64 characters of lowercase letters, digits and hyphens, with no hyphen at either end and no two in a row. The open standard wants it equal to the folder name. Claude Code also accepts a name that differs: the name sets the command, and the folder name still runs the skill. In a plugin, the name replaces the folder name in `/plugin-name:name`.
- The platform docs, which cover claude.ai uploads and the Skills API, refuse the words `anthropic` and `claude` and XML tags in a name. Claude Code loads such a name.
- Claude Code refuses a name with a zero-width, control, private-use or text-direction character, with any blank other than one space between words, or with `<` or `>`. Outside a plugin, it skips a skill folder called `synced` and loads nothing named `anthropic-skills` or starting with `anthropic-skills:`.
- `description`: 1 to 1,024 characters for the open standard and for uploads, with no XML tags. Claude Code shows `<` and `>` as `&lt;` and `&gt;`. The listing keeps the first 1,536 characters of `description` and `when_to_use` together, so put the main use first.

## YAML that breaks a description

In YAML a plain value ends where " #" starts a comment, and a strict reader refuses a plain value that holds ": ".

| Written as | YAML reads | Fix |
| - | - | - |
| `description: Finds dead links, and #anchors too. Use when ...` | `Finds dead links, and`: the rest is a comment | Quote the whole value. |
| `description: Totals: counts words per file` | Nothing: a strict reader refuses the frontmatter | Quote the whole value. |
| `description: "Reads C:\Uploads\docs. Use when ..."` | Nothing: `\U` must start an 8-digit character code, so a strict reader refuses the frontmatter | Write `\\`, or use single quotes. |
| `description: "Counts words. Use for word totals."` | The full text | None. |

Inside double quotes a backslash starts an escape: `\n` turns silently into a line break, and most other letters after a backslash are refused. Write a double quote there as `\"` and a backslash as `\\`. Inside single quotes, write a single quote twice. The validator prints the description the way a YAML reader takes it.

## Placeholders in the body

| Placeholder | Becomes |
| - | - |
| `$ARGUMENTS` | All text typed after the command. When no placeholder takes the arguments, Claude Code adds them at the end as `ARGUMENTS: ...`. |
| `$ARGUMENTS[0]`, `$0` | One argument by position, counted from 0. A value with spaces needs quotes when typed. |
| `$name` | An argument named in the `arguments` field; empty when that argument is missing. |
| `${CLAUDE_SKILL_DIR}` | The folder that holds SKILL.md, for project, personal and plugin skills. |
| `${CLAUDE_PROJECT_DIR}` | The root folder of the project. |
| `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_PLUGIN_DATA}` | The plugin's folder and its data folder; replaced only in plugin skills. |
| `${CLAUDE_SESSION_ID}` | The session ID. |
| `${CLAUDE_EFFORT}` | The effort level in use. |

Claude Code replaces the `${CLAUDE_...}` placeholders in the body even inside code spans, and no backslash stops it. To keep a literal `$` before a digit, before `ARGUMENTS` or before a declared argument name, put one backslash in front: `\$40` shows as $40, and `\$ARGUMENTS` names the placeholder without filling it.

## Running a bundled script

Write the launch line in the body with the path quoted, since the install folder may hold a space:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/count_keys.py" locales
```

Add: if python3 is not found, run the same line with python.

With no `allowed-tools` line, this command asks as usual, which is the default. When the user wants it to run with no prompt, add a rule that repeats the command up to its arguments, character for character, and one more for the `python` fallback:

```yaml
allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/count_keys.py" *) Bash(python "${CLAUDE_SKILL_DIR}/scripts/count_keys.py" *)
```

Claude Code replaces `${CLAUDE_SKILL_DIR}` in Bash rules too, so the rule and the command end up as the same text. The skills page shows this pattern with the path in quotes: `Bash("${CLAUDE_SKILL_DIR}/scripts/render.sh" *)` in `allowed-tools`, and the same quoted path in the command of the body. It says that the rule then matches the command, so the script runs without a prompt.

Limits of a grant:

- A `Bash` rule covers the Bash tool only. On Windows, Claude often runs commands through the PowerShell tool, and without Git Bash there is no Bash tool at all; there the command asks as usual. Claude Code does not replace `${CLAUDE_SKILL_DIR}` in a PowerShell rule.
- A deny or ask rule that matches the command still wins.
- An organization can make Claude Code ignore `allowed-tools` in project and personal skills; `/status` lists the skills affected.
- A folder looks like a bare git repository when it holds a `HEAD` file directly beside `refs` or `commondir`. When the closest repository at or above the working directory looks bare, a Bash command that holds `git`, or that Claude Code cannot parse, loses the grant.

## Injected commands

A backticked command with an exclamation mark directly before it, at the start of a line or after a space, runs while the skill loads, and so does a fenced block opened with three backticks and an exclamation mark. Its output replaces it before Claude reads anything.

- Prefer a command that Claude runs. When an injected command fails, the whole invocation stops, and Claude never sees the skill.
- Under bash, the default, any exit code other than 0 is a failure, apart from exit 1 of a few search and compare commands. A check script that reports findings with exit 1 needs `|| true` under bash. That is bash syntax: when the skill may run under PowerShell, give the script a flag that makes it exit 0 instead.
- An injected command never asks for permission. One that a deny rule matches stops the invocation. Outside auto mode, so does one that an ask rule matches or that no rule allows. In auto mode, a command that needs approval does not stop it: the skill loads, and Claude runs the command first. It still stops the invocation in a forked skill that sets `agent`, and in a session where Claude lacks the shell tool that runs injected commands.
- With no `shell` field, they run through the Bash tool where bash exists and through the PowerShell tool elsewhere. `shell: bash` stops the invocation on Windows without Git Bash.
- They start in the session's current folder, which moves after a `cd`, so build paths from `${CLAUDE_SKILL_DIR}` or `${CLAUDE_PROJECT_DIR}`.
- Each one gets the Bash tool's default timeout of 2 minutes.

## How long a skill stays

- Write rules that hold for the whole task: the rendered text enters the conversation once, and Claude Code does not read the file again on later turns.
- An `allowed-tools` grant ends at the next user message, while the text stays.
- After compaction, Claude Code puts back the most recent invocation of each skill, cut to 5,000 tokens, within 25,000 tokens for all skills together, newest first. Invoke the skill again for the full text.

## Outside Claude Code

Three places outside Claude Code accept only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`: uploads to claude.ai, the Skills API, and the `package_skill.py` packager. Any other key fails with an error there. Injected commands and the other body features of Claude Code do not work in claude.ai chat or in API requests.
