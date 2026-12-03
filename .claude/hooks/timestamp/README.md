# timestamp

A Claude Code hook that gives Claude the date, the weekday and the time as context with every prompt. Claude then knows what day it is, and how much time passed between two messages.

**Version:** 0.2.2

What Claude gets with each prompt:

```
[Current time: 2026-11-23 (Monday) 10:36]
```

## Why

With this hook Claude gets the date, the weekday and the time of day with each prompt. In a long session it can then tell how much time passed between two messages. The cost is one short line of context per prompt.

## In This Repo

The hook is on in this repo. The file `.claude/settings.json` holds it, so the hook comes with the `.claude` folder when you copy that folder into a project. There is no script to copy: the hook is one command in a settings file.

## Add It by Hand

Do this when you take only this hook, or when your project has a `.claude` folder already. Pick the settings file:

- `.claude/settings.local.json` in a project: for you alone, in that project. Start here
- `.claude/settings.json` in a project: for everyone who works in the repo
- `settings.json` in your user `.claude` folder: for every project on the PC

If you make `.claude/settings.local.json` as a new file in a git repository, add the line `.claude/settings.local.json` to the `.gitignore` of the project. Claude Code keeps the file out of git only from the first time it writes the file itself.

Add one of the three blocks. In a new file, paste the whole block. In a file with content, merge it inside the outer braces, never below them. With no `hooks` key, add the `"hooks"` key and its value. With a `hooks` key but no `UserPromptSubmit` list, add the `"UserPromptSubmit"` key and its list inside `hooks`. With a `UserPromptSubmit` list, add the entry to that list. Put a comma between two keys, and between two entries of a list. The change applies to a running session too.

You can also ask Claude to do it: "add the timestamp hook from this README to my local settings file".

### One Line for Every Shell

This is the block of this repo. The one command runs in `sh` (macOS, Linux), in Git Bash (Windows) and in PowerShell (Windows with no Git Bash).

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "echo `# <#` >/dev/null; date \"+[Current time: %Y-%m-%d (%A) %H:%M]\"; exit #> > $null; [string]::Format([cultureinfo]::InvariantCulture, '[Current time: {0:yyyy-MM-dd} ({0:dddd}) {0:HH:mm}]', (Get-Date))"
          }
        ]
      }
    ]
  }
}
```

How the line works: `sh` and bash run the `date` part and stop at `exit`, and the rest of the line is a comment for them. PowerShell reads the first part as a comment and runs the `Get-Date` part.

### Bash Only

For macOS, Linux, and Windows with Git Bash.

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "date \"+[Current time: %Y-%m-%d (%A) %H:%M]\""
          }
        ]
      }
    ]
  }
}
```

### PowerShell Only

For Windows. The `shell` key tells Claude Code to run the command in PowerShell, also on a PC that has Git Bash.

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "shell": "powershell",
            "command": "[string]::Format([cultureinfo]::InvariantCulture, '[Current time: {0:yyyy-MM-dd} ({0:dddd}) {0:HH:mm}]', (Get-Date))"
          }
        ]
      }
    ]
  }
}
```

In PowerShell the weekday is in English on every PC. In bash it follows the language of the system.

## Check It

Send any prompt and ask Claude what time it is. It answers with the time of your PC.

To test the command alone, run its plain form in your shell. It prints one line in square brackets.

```bash
date "+[Current time: %Y-%m-%d (%A) %H:%M]"
```

```powershell
[string]::Format([cultureinfo]::InvariantCulture, '[Current time: {0:yyyy-MM-dd} ({0:dddd}) {0:HH:mm}]', (Get-Date))
```

Inside a settings file the command is a JSON string, so each `"` of it is written as `\"`.

## Switch It Off

Take the timestamp entry out of the `UserPromptSubmit` list of the settings file that holds it. When the `hooks` block holds nothing else, you can delete the whole block.

## License

MIT. The license file is at the root of this repo.
