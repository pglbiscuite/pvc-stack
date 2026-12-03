# claude-md

<p align="center"><img src="assets/claude-md-start.jpg" alt="claude-md" width="360"></p>

> A starter CLAUDE.md of voice rules and chat tone for Claude Code: plain words and no AI tells.

**Version:** 0.1.2

A `CLAUDE.md` to copy into a project. It gives Claude one voice for everything it writes for you: short sentences, plain words, and a list of phrases it must not use. A second part sets how Claude talks to you in chat. Made by Pro Vibe Coding, in use since July 2026.

## What Is in the File

| Part | What it does |
|---|---|
| The Voice | The target: short sentences, plain words, the point said directly |
| Universal AI Slop Filter | Rules that catch the common AI tells, most with words to use in their place |
| Voice Rules (Edit to Taste) | House rules of one voice. Keep them, swap them or cut them |
| Chat Tone | How Claude talks to you in chat: no praise openers, measured and direct |

## Install

1. If the project has a `CLAUDE.md` already, do not copy over it. Paste the parts you want into your file.
2. If the project has no `CLAUDE.md` yet, copy `CLAUDE.md` from this folder to the root of your project.
3. Start a new Claude Code session. Claude loads the file when a session starts.

In a project that relies on an `AGENTS.md`, Claude Code by default stops reading that file once the project has a `CLAUDE.md` or a `CLAUDE.local.md`. To keep it loaded, put the line `@AGENTS.md` on its own line under the first line of the new `CLAUDE.md`, then start a new session.

To use the rules in every project on your machine, put them in the `CLAUDE.md` of your user `.claude` folder.

## Make It Yours

- Change the first line to the name of your project.
- Go through "Voice Rules (Edit to Taste)". These rules reflect one voice. Keep the ones that fit yours.
- Change the "Chat Tone" part to the way you want Claude to talk to you. This part is one person's taste. When the project file is shared with a team, put this part in the `CLAUDE.md` of your user `.claude` folder, or in a `CLAUDE.local.md` at the root of the project, with that file name in your `.gitignore`.
- Add the facts of your project after the rules: what it is, how to run it, what Claude must never do. The skill `pvc-claude-md` in this repo audits that part and keeps it current.
- Never write a key, a token or a password into a `CLAUDE.md`, a `CLAUDE.local.md` or a file that one of them imports: Claude gets these files in full in every session, and the project file is shared through version control. Keep such a value in an environment variable or in a `.env` file that git ignores, and name only the variable in the `CLAUDE.md`.
- A line in a `CLAUDE.md` is guidance and no lock: Claude follows it most of the time, and can still decide that it does not apply. A rule that must hold every time belongs in a settings file, as a permission deny rule or a `PreToolUse` hook.

## License

MIT. The license file is at the root of this repo.
