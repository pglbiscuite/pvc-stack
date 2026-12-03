# pvc-stack

<p align="center"><img src="assets/pvc-stack-banner.jpg" alt="pvc-stack"></p>

> A Claude Code setup in one `.claude` folder: skills, hooks, output styles and a status line.

Made by Alexandru Bogdan. This is the setup I use with Claude Code every day, cleaned up and put under one MIT license. The `.claude` folder of this repo has the same shape as the `.claude` folder of a project, so you can copy that whole folder into a project, or take one item.

<!-- stack:catalog:start -->

**Skills**

| Skill | Version | What it does |
|---|---|---|
| [pvc-cache-bump](.claude/skills/pvc-cache-bump/) | 1.1.0 | Stamp one fresh ?v= token on the local CSS, JS and icon references of a static site, and check that none was missed. |
| [pvc-claude-md](.claude/skills/pvc-claude-md/) | 0.0.20 | Audit, improve and update a CLAUDE.md file, and rotate old lab notes. |
| [pvc-end-set](.claude/skills/pvc-end-set/) | 0.1.6 | Close a work set in one go: lab notes, memory notes, a local commit and the /compact line. |
| [pvc-git-commit-message-local](.claude/skills/pvc-git-commit-message-local/) | 0.6.0 | Write a commit message in the PVC format (a version headline, one bullet per change) and commit locally, with no push. |
| [pvc-roadmap-writer](.claude/skills/pvc-roadmap-writer/) | 0.2.4 | Write and update linear roadmap files with tick-box steps and one finish line. |
| [pvc-skill-developer](.claude/skills/pvc-skill-developer/) | 0.1.3 | Build and repair Claude Code skills that load at the right moments and work on the first run. |

**Output styles**

| Output style | Version | What it does |
|---|---|---|
| [eli5](.claude/output-styles/eli5.md) | - | Short plain answers in Simplified Technical English: what was done, did it work, what to do next. |
| [fast-replies](.claude/output-styles/fast-replies.md) | - | The answer in one line first, then numbered one-line ideas in plain words. |
| [tldr-eli10](.claude/output-styles/tldr-eli10.md) | - | One TLDR line first, then one line per idea in plain words. |

**Hooks**

| Hook | Version | What it does |
|---|---|---|
| [timestamp](.claude/hooks/timestamp/) | 0.2.2 | Give Claude the date, the weekday and the time as context with every prompt. |

**Status lines**

| Status line | Version | What it does |
|---|---|---|
| [simple-row](.claude/statusline/simple-row/) | 0.4.1 | One status row: model, effort level, context window, usage limits (Pro, Max and Ultra plans) and the ultracode switch. |

**Templates**

| Template | Version | What it does |
|---|---|---|
| [claude-md](templates/claude-md/) | 0.1.2 | A starter CLAUDE.md of voice rules and chat tone: plain words and no AI tells. |

<!-- stack:catalog:end -->

## What Is in the Folder

```text
.claude/
├── settings.json    switches the timestamp hook on
├── skills/          one folder per skill, with its SKILL.md
├── hooks/           one folder per hook, with its settings lines
├── output-styles/   one file per output style
└── statusline/      one folder per status line, with the script and the settings lines
```

Of these five, Claude Code reads `settings.json`, `skills/` and `output-styles/`. The folders `hooks/` and `statusline/` hold files to copy, and they do nothing where they sit.

## Install

1. Get the files:

   ```bash
   git clone https://github.com/pglbiscuite/pvc-stack
   ```

   On a PC with no Git, use the **Code** button on the GitHub page and pick **Download ZIP**.

2. Pick one of the two ways.

   **The whole setup.** If your project has no `.claude` folder yet, copy the `.claude` folder into your project. You get every skill, every output style and the timestamp hook in one step. If Claude Code runs in the project while you copy, restart it, since it reads style files when it starts. If your project has a `.claude` folder already, do not copy over it: the copy replaces your files that have the same name, your `settings.json` too. Take the items you do not have yet one by one, as in the table below, and add the hook block from `.claude/hooks/timestamp/README.md` to your own settings file.

   **One item.** Copy what you want into your project, to the place that the table shows. Keep the names: the `name` field in the `SKILL.md` of a skill sets its command, the folder name invokes the skill too, and the Agent Skills standard wants the two to be equal.

   | Item | Copy | Then |
   |---|---|---|
   | A skill | its folder to `.claude/skills/` | nothing: Claude Code picks the skill up in the running session. If the skill does not show, run `/reload-skills` |
   | An output style | its file to `.claude/output-styles/` | restart Claude Code, since in the terminal it reads style files when it starts. Then pick the style with `/output-style` or in `/config` |
   | A hook | nothing | paste the settings lines from its README into a settings file |
   | A status line | its folder to a place that stays | paste the settings lines from its README into a settings file |
   | A template | if your project has no `CLAUDE.md` yet, its `CLAUDE.md` to the root of your project. If it has one, paste the parts you want into that file. In a project that relies on an `AGENTS.md`, a first `CLAUDE.md` by default stops Claude Code from reading that file: the README of the template has the line that keeps it loaded | start a new session, since Claude reads a `CLAUDE.md` when a session starts |

   The skill `pvc-end-set` needs `pvc-claude-md` and `pvc-git-commit-message-local` next to it in `.claude/skills/`.

3. Run `/skills` and check that the skill is in the list.

To use an item in every project on your machine, follow the table with the `.claude` folder in your user folder in place of the project's: a skill goes to `.claude/skills/` there, an output style to `.claude/output-styles/` there, and the settings lines of a hook or a status line go into the `settings.json` of that folder. From the template, paste the parts you want into the `CLAUDE.md` of that folder.

## What Runs by Itself

One thing. The file `.claude/settings.json` switches on the hook `timestamp`. Before each prompt it runs one command that prints the date and the time. Claude Code gives that line to Claude as context, so Claude knows what day it is. The command reads no file and sends nothing.

When you start Claude Code in a folder for the first time, it asks if you trust the folder. In an interactive session the hook does not run before you say yes. In some cases the hook runs with no yes for the folder itself. A run with `claude -p` or the SDK shows no question and treats the folder as trusted. And a yes for a parent folder can cover the folders inside it. A git repository inside that folder, such as a clone of this repo, is not covered: there an interactive session asks.

To switch it off, take the timestamp entry out of the `UserPromptSubmit` list of the settings file that holds it. When the `hooks` block holds nothing else, you can delete the whole block.

Nothing else runs by itself. A skill runs when you call it, or when Claude picks it for a request that fits its description. An output style applies when you pick it. Claude Code saves the pick in the `.claude/settings.local.json` of the project, and `/output-style default` switches back. The status line starts only after you add its lines to a settings file of your own.

## Update

Run `git pull` in your copy of the repo, or download the ZIP again if you got the files that way. Then copy the item again. After a new copy of an output style, restart Claude Code. For a hook or a status line, put the new settings lines from its README in place of the old ones. For the template, paste the new parts into your `CLAUDE.md`, as the table shows. If you changed your copy, compare the two before you copy over it.

## License

MIT. See [LICENSE](LICENSE).

Claude and Claude Code are trademarks of Anthropic. This project is independent. It is not affiliated with, endorsed by, or sponsored by Anthropic.
