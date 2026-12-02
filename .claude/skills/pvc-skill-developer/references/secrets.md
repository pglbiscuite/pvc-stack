# Secrets and private values

Facts from the Claude Code docs on memory, subagents, the .claude directory, skills and settings, as of 2026-11-27, and on hooks, as of 2026-12-02. Read this file when the skill you build saves or sends content, reads a credential file, runs a script that handles a secret, or sends data to an outside service.

## What to keep out

- Secrets: API keys, access tokens, passwords, cookies and session ids, private keys, connection strings and URLs with a credential in them.
- Private values: machine paths such as a home folder path, user names, client and customer names, private email addresses, and figures from client work or from a bank or tax record.

## In the files you write for the skill

- Its text, examples, fixtures, tests, scripts and hook files hold no secret and no private value. Write a placeholder where a value would go, such as YOUR_API_KEY, `<project-ref>` or a path from the project folder.
- A fixture holds made-up values of the same shape. Never copy a real config, .env file or credentials file into one.
- When the conversation holds a value, such as a bearer token in a curl call or a database URL with its password, write the command with a variable in its place, such as `curl -H "Authorization: Bearer $API_TOKEN"` in bash and `curl.exe -H "Authorization: Bearer $env:API_TOKEN"` in PowerShell, and say where the user sets it.
- A hook that needs a key or a webhook URL reads it from an environment variable. `.claude/settings.json` is meant to be committed, so its hook entry names the variable, never the value. In an `http` hook, header values take `$VAR_NAME`, but only for the variables listed in `allowedEnvVars`. The docs give no such form for the `url` field, so a webhook URL that is a secret needs a command hook whose script reads the variable.

## In the skill you build

At each step that saves or sends content, the body says in one sentence what never goes in. Fit the sentence to the place:

| The step writes | One sentence for it |
| - | - |
| A commit message, a README, a page or a report that others read | Keep keys, tokens, passwords and connection strings out of the commit message, and machine paths and client names too; name the variable that holds a value instead. |
| CLAUDE.md, a rules file or memory | No secret goes into CLAUDE.md or memory, since later sessions load it; name the variable or the secret store instead. |
| Notes or a log of a run | Name a secret found in the input by its kind and place, such as an API key at config.js:12, and never copy its value. |
| A web request | The request takes its key from an environment variable and carries no other secret, and the step names the service that gets the data. |

The validator of this skill warns when a skill saves or sends content and no line of SKILL.md or references/ keeps secrets out. It reads plain wording, so any sentence above keeps it quiet.

## Files that Claude Code loads into sessions

- CLAUDE.md files load at the start of every session. CLAUDE.local.md loads with them and is treated the same way: it belongs in .gitignore, so it stays out of commits, but it still enters every session.
- A subagent that is not a fork starts with the same CLAUDE.md files, CLAUDE.local.md, the project rules and any AGENTS.md loaded as project instructions. The built-in Explore, Plan and web-fetch agents skip them.
- AGENTS.md loads as the project instructions when the working folder and the folders above it hold no CLAUDE.md or CLAUDE.local.md.
- Rules in `.claude/rules/` load every session, or when Claude works with files that match their paths.
- With auto memory on, the first 200 lines or 25KB of MEMORY.md load at the start of each session, and the memory files stay when Claude Code deletes old transcripts.
- A skill's SKILL.md enters the conversation when the skill runs and stays there, and project skills are meant to be committed.

So a secret goes into none of these files, CLAUDE.local.md included. Name the environment variable or the secret store instead. A machine path or a client name that every session needs can go into CLAUDE.local.md, which stays out of commits; a secret cannot.

## Scripts that handle a secret

- Read the secret from an environment variable the user sets. Never take it on the command line: Claude Code writes each tool call, the command included, and its output into the session transcript, a plain text file on disk.
- Never print or log the value. Show by name that it is there: `[ -n "$API_TOKEN" ] && echo "API_TOKEN set" || echo "API_TOKEN missing"` in bash, `if ($env:API_TOKEN) { 'API_TOKEN set' } else { 'API_TOKEN missing' }` in PowerShell.
- When the script reports a secret it found, it gives the file, the line and the kind, never the value.

## Credential files and outside services

- Open no credential file the job does not need, such as .env, .npmrc, .netrc, auth.json, a private key or a cloud credentials file. A read of a .env file writes its values into the transcript. When the job needs the names in a .env file, list the names only: `grep -o '^[A-Za-z_][A-Za-z0-9_]*=' .env` in bash, `Select-String -Path .env -Pattern '^[A-Za-z_][A-Za-z0-9_]*=' | ForEach-Object { $_.Matches[0].Value }` in PowerShell.
- When the skill sends data to an outside service, its body names the service and what goes there, so the user knows before the first run.

## A secret in the input

A skill that reads a diff, a transcript, a log, a config or a screen recording can meet a secret there. It names the secret by kind and place in its output, never by value, and tells the user to rotate a key that sits in a committed or shared file.
