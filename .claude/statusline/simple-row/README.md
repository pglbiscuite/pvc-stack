# simple-row

A status line for Claude Code in one row: the model, the effort level, the context window, your usage limits and the ultracode switch.

**Version:** 0.4.1

```
Opus 5.5 · high | context █████░░░ 63% | 5h ████░░░░ 45% | week ███████░ 91% | 2h 58m | 5d 14h | ON
```

In the terminal the empty part of a bar is a dark slot. This page draws it as `░`. The script draws the slot in the black of the terminal's palette, so the bars are made for a dark theme.

## What It Shows

| Part | Meaning |
|---|---|
| `Opus 5.5` | The model of the session |
| `high` | The effort level, in a color for each level: `low` green, `medium` yellow, `high` orange, `xhigh` red. The word `max` gets three colors. A model with no effort levels gets no such part |
| `fast` | Not in the sample row. The word shows in yellow, after the model and the effort level, while fast mode is on |
| `context` | How full the context window is |
| `5h` | The 5-hour usage limit. It shows when your plan has such a limit |
| `week` | The 7-day usage limit |
| `2h 58m` | The time left to the reset of the 5-hour limit, in purple |
| `5d 14h` | The time left to the reset of the 7-day limit, in green |
| `ON` | The ultracode switch: `ON` in pink or `OFF` in grey, from the `ultracode` key of your settings files |

The times come after the limits, in the same order. A limit with no known reset shows no time.

A bar turns yellow from 60 percent and red from 85 percent.

The colors follow the palette of your terminal. Orange and purple are the two exceptions, and the row uses a fixed color of the 256-color table for each: the basic palette has no orange, and its magenta is too close to the pink of `ON`.

Claude Code sends the 5-hour and the 7-day limit to Pro, Max and Ultra subscribers of claude.ai. With an API key it sends no limits, and the row has no limit parts. Behind a Claude apps gateway with spend limits it sends a spend limit, and the row does not show that one.

In a narrow terminal the bars get shorter, then they go away, then the times go away, then the ultracode part goes away. The fit counts one column for each character, so a model name with wide characters can make the row wider than the terminal.

## The Ultracode Part

The `ON` or `OFF` at the end of the row is the ultracode switch. The row shows it with no word in front.

Claude Code does not tell a status line if ultracode is on. So the script reads the key `ultracode` from your settings files. The nearest file wins, and a file larger than 1 MB is passed over:

1. `.claude/settings.local.json` in the project
2. `.claude/settings.json` in the project
3. `settings.json` in your user `.claude` folder, or in the folder that `CLAUDE_CONFIG_DIR` names

With `true` the row shows `ON`. With `false` it shows `OFF`. When no file has the key, the row leaves the part out.

The part shows what these three files say, and the row cannot know more. These cases hold on Claude Code 2.1.284 or later:

- The script takes the two project files from the folder where Claude Code was started. After `/cd` Claude Code reads the project files of the new folder. On macOS and Linux, a session started in a subfolder of a git repository reads the local file at the root of the repository. The script follows neither.
- The script does not read managed settings or a value of the `--settings` option. Both rank higher than the three files.
- The script does not see a change that holds for one session: `claude --effort ultracode` at the start, or `/effort ultracode` and `/effort ultracode off` inside the session.
- With the key at `true`, a session starts with ultracode on only when dynamic workflows are enabled for you and your model supports the `xhigh` effort level. The row shows `ON` either way.

## What You Need

- Windows with Windows PowerShell 5.1. Every Windows 10 and Windows 11 PC has it. PowerShell 7 works too.
- Claude Code 2.1.119 or later.
- Nothing to install.

On macOS and Linux the script runs only with PowerShell 7 (`pwsh`).

## Install

1. Copy the folder `simple-row` to a place that stays. A good place is `.claude/statusline/simple-row/` in your user folder.
2. Add this block to a Claude Code settings file: `settings.json` in your user `.claude` folder, or `.claude/settings.local.json` in one project. Put in the full path of the script, with forward slashes. If you make `.claude/settings.local.json` as a new file in a git repository, add the line `.claude/settings.local.json` to the `.gitignore` of the project.

```json
{
  "statusLine": {
    "type": "command",
    "command": "powershell -NoProfile -ExecutionPolicy Bypass -File \"C:/Users/<you>/.claude/statusline/simple-row/statusline.ps1\"",
    "refreshInterval": 60
  }
}
```

If the settings file is there already, keep what it holds. Paste only the `"statusLine": { ... }` part inside its outer braces, with a comma after the entry before it. A second pair of outer braces breaks the file. At the start of the next interactive session Claude Code shows a Settings Error, and nothing in the file applies until you fix it.

3. Save the settings file. Claude Code loads its settings again and runs the script as soon as you save, so a running session needs no restart. The context bar and the limits fill in after the first reply.

The command works when Claude Code runs it through Git Bash and when it runs it through PowerShell. With PowerShell 7, write `pwsh` in place of `powershell`.

The flag `-ExecutionPolicy Bypass` is needed on most PCs. Windows at its default script policy runs no script file. The flag lets this one script run, for this one start of PowerShell, and it changes no setting of the PC.

## Check It

Run the script with the full path from your settings block, and add `-SelfTest`:

```
powershell -NoProfile -ExecutionPolicy Bypass -File "C:/Users/<you>/.claude/statusline/simple-row/statusline.ps1" -SelfTest
```

With PowerShell 7, write `pwsh` in place of `powershell`. It prints six sample rows, then the effort words in their colors, and ends with `selftest: ok` and the number of checks.

## When the Row Stays Empty

- Claude Code runs a status line only in a folder you trusted. Accept the trust question for the folder.
- The command needs the flag `-ExecutionPolicy Bypass`, as in the block of this page. Without it, Windows at its default script policy runs no script file.
- A company PC can set the script policy by Group Policy. Then the flag does not help, and the row stays empty.
- The path in the settings block needs forward slashes.
- The setting `disableAllHooks` at `true`, the managed setting `allowManagedHooksOnly` and a start with `--safe-mode` each turn off a status line that comes from your own settings files.
- For more detail, start Claude Code with `claude --debug`. The log then holds what the command wrote to stderr, and its exit code for the first run of a session.

## How It Works

Claude Code sends the session as JSON to the script on each update. The script reads the model name, the effort level, `fast_mode`, `context_window.used_percentage` and `rate_limits`, and prints one line. `refreshInterval` draws the row again each minute, so the time left keeps moving while a session sits idle.

The script never fails a session. On any error it still prints a short row and ends with exit code 0.

The script reads three settings files for the one key `ultracode`. On each update it writes no file and sends nothing. The self-test writes four small settings files to a temporary folder and deletes them at the end.

The file is plain ASCII. The bar cell and the dot are built from character codes, and the output goes out as UTF-8. So Windows PowerShell 5.1 shows them right in every code page.

## License

MIT. The license file is at the root of this repo.
