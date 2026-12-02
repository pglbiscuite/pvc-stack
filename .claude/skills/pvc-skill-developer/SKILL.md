---
name: pvc-skill-developer
description: "Builds and repairs Claude Code skills, the SKILL.md folders that teach Claude a task, so they load at the right moments and work on the first run. Use when asked to create, write, build, scaffold or make a skill, to turn a workflow or this conversation into a skill, to add a custom slash command, or to improve or fix a skill, such as one that never triggers or loads on everything ('my invoice skill never gets used'). Also use when the user keeps giving Claude the same steps by hand and wants them saved for reuse. Checks first whether a hook, CLAUDE.md, a subagent or an MCP server fits the job better, and pairs a skill with a hook when something must happen every time. Not for running a skill that already works, or for editing settings or hooks when no skill is involved."
license: MIT
metadata:
  version: "0.1.2"
---

# Skill developer

Build or repair a Claude Code skill for the project in front of you. Work as you normally would, and add the steps below.

Keep secrets and private values out of every file you write for the skill: its text, examples, fixtures, tests, scripts and hook files hold no key, token, password, cookie or connection string with a credential, and no machine path, user name or client name. Write a placeholder such as YOUR_API_KEY where a value would go, and build fixtures from made-up values of the same shape, never from a copy of a real config or .env file.

## 1. Pick the right feature

Choose by what must happen:

- A rule or fact that every session needs belongs in CLAUDE.md. A secret never does: CLAUDE.md names the variable that holds it.
- Something that must happen every time, or with no one asking, needs a hook in the settings. A skill is guidance that Claude applies with judgment, so it cannot promise that. Build the hook.
- A hook on the Edit and Write tools does not see files that shell commands change. Put the one rule Claude must follow for those into one CLAUDE.md line.
- Isolated work that should return only a summary is a subagent in `.claude/agents/`.
- Outside tools or data come from an MCP server.
- A custom slash command is a skill.
- Steps, knowledge or a workflow that Claude needs on some tasks: a skill.

When you choose something other than a skill, or add a hook, say why in one line. For a hook, use a settings or hooks skill when the session lists one. Read [references/right-feature.md](references/right-feature.md) when the choice is unclear or the build includes a hook; it links the hooks docs.

## 2. Read the project

- Read CLAUDE.md and the skills in `.claude/skills/`. Name the new skill in their pattern and keep a prefix they share. Leave this skill out when you read the pattern; with no other skill there, use a plain name for the job.
- Check the name against the names Claude Code uses. A skill can replace a bundled skill or built-in command with the same name. Claude is told to run a `verify` or `simplify` skill before each commit. Where `/ship` is available, `ship`, `ship-local` and `steward` do not load. [references/troubleshooting.md](references/troubleshooting.md) gives each condition.
- Write in the project's language and follow its style rules. With none, write plain short sentences and give instructions in the imperative.
- Build for this project's tools and files. Support other stacks only when asked.
- Note the state of `.claude/`: whether `.claude/skills/` exists, and whether a skill of the same name is there. The install command depends on it. A skill of that name in the user's personal skills folder wins over a project skill, so choose another name then.
- To turn the conversation into a skill, reuse what it settled: the order of work, the user's corrections, the output shape. Ask only about what is missing. When nobody can answer, decide it and list the decision in the hand-over.

## 3. List the hard cases before you write

Make a short private list of the cases where a quick build goes wrong. Take them from four places:

- The project's files: odd or legacy entries, files where tabs or whitespace carry meaning, generated folders, a second copy of the same data.
- The field convention, when the output follows one (a changelog, a license, a commit message): two or three authoritative sources, and the rules a quick build skips.
- The inputs: empty, huge, a second run over the skill's own output, a wrong or half-done state, another operating system, and a run that checks nothing.
- The secrets in the input: a key in a diff, a password in a transcript, a token in a config the skill reads. The skill names such a value by its kind and place, such as an API key at config.js:12, and never copies it.

For each case decide: handle it, refuse with a clear message, or leave it out and say so in the hand-over. When a case needs a choice the user did not ask for, such as writing a second release section, have the skill stop and ask. Build fixtures for the cases that change what the skill does: one fixture can hold several cases, and three to five fixtures cover most jobs. Keep the list itself out of the skill.

## 4. Write the description

Claude picks a skill by its name and description, plus `when_to_use` where it is set, and `paths` can limit a skill to matching files. The body is read only after that.

- Start with the main use. Then say when to use it, with phrasings a user would type, including one that names the need without the key word.
- When a neighbour job exists, add the boundary: what the skill is not for.
- Keep it to the job. A line such as "use whenever you edit files" loads the skill into almost every task.
- Write one double-quoted YAML string, with single quotes inside for example phrasings, and a backslash written as `\\`. In YAML a plain value ends where " #" starts a comment, and a strict reader refuses a plain value that holds ": ".
- Stay within 1,024 characters, the limit of the open standard. Write no angle brackets: write [file] instead of <file>.

```yaml
description: "Checks that every key in locales/en.json exists in the other locale files and reports each missing or unused key with file and line. Use when asked to check translations or find missing keys, or when a page shows a raw key such as 'checkout.title'. Not for translating text or adding a language."
```

## 5. Write the body

Test every line: does Claude need it while the skill runs? The body stays in context once it loads, so each line costs on every use.

- Leave out sections that list triggers, rubrics, install notes, test notes or sources. Triggers and limits belong in the description; test notes and sources go in a references file or stay out.
- Add one rule for each hard case you handle or refuse, where it applies: "If locales/ holds no JSON file, say that nothing was checked and stop."
- When the skill saves or sends anything, such as an instruction file, memory, notes, a report, a log, a commit message, a README, a page or a web request, give each step that saves or sends one sentence on what never goes in: no secret, and no machine path or client name where others read it. The sentence names the variable or the place that holds a value instead. A secret never goes into CLAUDE.md, CLAUDE.local.md, AGENTS.md, a rules file or memory, since Claude Code loads them into sessions. Read [references/secrets.md](references/secrets.md) when the skill saves or sends content, reads a credential file, runs a script that handles a secret, or sends data to an outside service.
- Show the main output once, in full. For each other output shape, such as a refusal or nothing found, show only the lines that differ. Take every example from a real run on a fixture.
- When the skill's reply is Markdown, tell Claude to send it as plain Markdown, outside a code block.
- Write rules that hold for the whole task, such as "after each change to a locale file, run the key check again". Claude Code does not read the file again after it loads, and after compaction it may keep only the start, so put the key rules first.
- Write commands that run in bash and in PowerShell, or give both forms: on Windows, Claude often runs commands through PowerShell.
- Aim for the shortest body that holds the steps, the hard-case rules and the examples. A one-job skill rarely needs more than 150 lines. Move rare-case rules and long reference material into `references/`, with one line that says when to read each file.
- State a fact about Claude Code only when the docs back it.

## 6. Set permissions and invocation

- Write no `allowed-tools` line by default. It pre-approves the listed tools for the turn that invokes the skill and restricts nothing; `disallowed-tools` takes tools away. Without it, each tool asks as usual.
- Never pre-approve a bare `Bash`, `Edit`, `Write` or `Read`, or a rule that allows a program with any arguments, such as `Bash(python3 *)` or `Bash(git *)`.
- When the user wants a command to run with no prompt, add one rule for that exact command, and write the rule and the command as the same string. A `Bash` rule covers the Bash tool only. Read the permissions part of [references/frontmatter.md](references/frontmatter.md) first.
- Have Claude run bundled scripts as normal commands. Avoid injected commands, the shell commands that a body marks with an exclamation mark and backticks so that Claude Code runs them while the skill loads: one that fails stops the whole skill, and outside auto mode so does one that no rule allows.
- Keep model invocation on for a skill that users ask for in plain words, even when it edits project files. Set `disable-model-invocation: true` when the user should pick the moment: the skill publishes, sends, deploys, commits, pushes or deletes, or the user wants it to run only when typed.

Read [references/frontmatter.md](references/frontmatter.md) before you set any field beyond name and description.

## 7. Bundle scripts for deterministic work

Parsing, checking and converting belong in a script that Claude runs and does not read. Use the standard library only, and install nothing.

- Build the script's path from the variable CLAUDE_SKILL_DIR, written with a dollar sign and braces around the name. It points to the skill folder for project, personal and plugin skills; Claude Code replaces the variable CLAUDE_PLUGIN_ROOT only in plugin skills. Quote the whole path, since it may hold a space. [references/frontmatter.md](references/frontmatter.md) shows the launch line written out.
- Give the launch line a fallback for systems without `python3`, such as "if python3 is not found, run the same line with python".
- Give exit codes that tell the outcomes apart: 0 clean, 1 findings, 2 nothing checked or a wrong call. A run that checks nothing must never read as clean. A hook script follows the hook's codes instead: exit 2 blocks the action, or sends stderr to Claude or only to the user, depending on the event.
- Let Claude pass the user's arguments to the script. Do not paste `\$ARGUMENTS` into a shell line: it holds whatever the user typed.
- Have a script read a secret from an environment variable the user sets, never from its command line, and never print or log the value: it prints the variable's name and whether it is set.
- Put tests next to the script, for example in `tests/`, and keep their fixtures out of the script's default scan.

## 8. Verify

Size the testing to the job, and reuse each test run: its output can serve as the skill's example.

1. Run the script's tests, if there are any, and run the validator once (point 5 has the command): a frontmatter fault makes the next two points void.
2. Give a fresh agent the skill and the fixtures. Ask it to follow the skill on each fixture and report each place where the text made it guess, and do not explain the skill to it. Fix what it found and start a new round. Stop when a round finds nothing that changes behaviour; two or three rounds are usually enough.
3. Test the description with three or four requests that should load the skill and two near ones that should not. When the skill is installed, a fresh agent in the project shows whether it loads. When it is not installed yet, give a fresh agent the names and descriptions of the project's skills plus yours, in the text the validator prints for it, and ask which one it would load for each request.
4. Test on fixtures or copies. When a test must touch one of the user's real files, copy the file first and put that copy back afterwards; use no git command that discards other changes. Delete throwaway fixtures.
5. Run the validator last. Fix every error, and fix each warning or name it in the hand-over. Use python where python3 is not found:

   `python3 "${CLAUDE_SKILL_DIR}/scripts/validate_skill.py" path/to/skill`

   It prints the description the way a YAML reader takes it. Check that every trigger survived.

## 9. Install and hand over

- Install into `.claude/skills/<name>/` unless the user named another place.
- When a write into `.claude/` is refused, do not reach it another way, such as a shell move. Stage the finished folder in the project under its final name, for example `staged/<name>/`, and give the install command for this project's state, in bash and in PowerShell:

  ```
  mkdir -p .claude/skills && mv staged/<name> .claude/skills/ && rmdir staged
  New-Item -ItemType Directory -Force .claude\skills | Out-Null; Move-Item staged\<name> .claude\skills\; if ($?) { Remove-Item staged }
  ```

- For a hook, stage its settings entry and its script as well. When `.claude/settings.json` exists, tell the user to merge the entry into that file and never to copy a file over it.
- When the new folder replaces an old one, move the old one aside, move the new one in, and delete the old one last. Stop at a failed step: chain with `&&` in bash and with `if ($?) { ... }` in PowerShell.
- Claude Code picks up a new or edited skill in the running session. If it does not show, `/reload-skills` loads it. Ask for no restart, in the skill or in the closing message.
- Stop or finish every background agent before the closing message.
- Keep the closing message short: what the skill does, how to trigger it, the decisions you made, and what you did not test.

## Repair a skill that does not trigger or misbehaves

Run the validator on the skill first. Then check all seven points in this order, and fix every cause you can prove. Faults often stack: a skill whose frontmatter parses can still miss its requests when the description is vague.

1. Frontmatter: `---` on line 1, and YAML that parses. A broken frontmatter loses its fields: `/name` still runs the skill, but Claude cannot match its description. Where the session allows it, `claude plugin validate .claude/skills` shows whether Claude Code itself reads the frontmatter.
2. File and folder: a file called `SKILL.md`, in that exact case, in `.claude/skills/<name>/`.
3. Description: the job and the requests it is for, in the words the user types.
4. A neighbour skill whose description covers the same requests.
5. `disable-model-invocation: true`, which keeps the description out of Claude's context.
6. A skill listing over its budget, which drops descriptions when many skills are installed.
7. A name clash: an enterprise skill wins over a personal one, which wins over a project one. Plugin skills carry their plugin's name in front and do not clash. A name Claude Code uses has the effects of step 2.

Change as little as needed, and keep the owner's steps and content. When you move content to a reference file, add the line that says when to read it. When that content answers other requests, keep the description to the job, and say in the hand-over how the content is reached now, for example through one CLAUDE.md line that points to the file. Then verify and install as in steps 8 and 9. Read [references/troubleshooting.md](references/troubleshooting.md) when the cause is outside this list or the skill fails while it runs.

Read [references/sharing.md](references/sharing.md) when the skill must reach people beyond this project, and [references/sources.md](references/sources.md) only when asked where these rules came from.
