# pvc-cache-bump

A Claude Code skill for a static HTML site with no build step. Before an upload, it puts one fresh `?v=` token on every local CSS, JS and favicon reference in the HTML pages. Browsers and CDNs then fetch the new files. Version 1.1.0.

## What it does

- Finds every `.html` and `.htm` page under the site folder you name.
- Puts one token on every local reference. That is the `href` or `src` of a `link` or `script` tag whose value ends in `.css`, `.js` or `.mjs`. It is also the `href` of a `link` whose `rel` holds the word `icon`.
- Adds `?v=TOKEN` to a reference with no query. In a query with a `v` parameter, it changes only the `v` value and keeps the other parameters and the part after `#`.
- Takes today's date as the token, such as `20261125`. A second bump on the same day adds a letter: `20261125a`, then `b`, and after `z` it goes on with `aa` to `zz`.
- Reads every page again after the bump and lists each reference that does not hold the new token, a straggler.
- Changes only the tokens. Line ends, a UTF-8 byte order mark and every other byte of a page stay as they were.
- Has Claude run a dry run before any bump and show you what would change.

## What it does not do

- Purge a CDN or Cloudflare cache, set cache headers on a server, or upload, commit or deploy anything.
- Rename files to fingerprinted names, or work on pages that a build tool makes.
- Version imports inside CSS and JS files, such as `@import`, `url()` and `import` lines. A page that loads an ES module gets a note in the report.
- Version `img` tags, `srcset` or inline styles.
- Touch a value that is not local: one that starts with a scheme such as `https:`, with two slashes or with `#`.
- Change a query with no `v` parameter, such as `css/fonts.css?family=Inter`. It lists it as a foreign query and leaves it as it is.
- Read tags inside comments, or inside the text of `script`, `style`, `textarea` and `title` elements, or inside a closed `pre` or `code` element, which it takes for a code sample. A browser loads a `link` or `script` tag in a `pre` or `code` element all the same.
- Read a page saved as UTF-16 or UTF-32, a page with a NUL byte, or a page that is a link. It skips such a page and lists it.

Two more limits. A dry run may not see that another program holds a page open, or on Windows that the rights of a folder forbid new files. A bare value, one with no quotes around it, gets its token without quotes, so an HTML validator may flag the `=` in it.

## Requirements

Claude Code, and Python 3.9 or later for the bundled script. The script uses the standard library only, so there is nothing to install. See [REQUIREMENTS.md](REQUIREMENTS.md).

## Install

**From the pvc-stack repo:** clone `https://github.com/pglbiscuite/pvc-stack`, then copy the folder `.claude/skills/pvc-cache-bump` to one of the two places below. Keep the folder name `pvc-cache-bump`, the same as the name in SKILL.md. In the commands below, replace `path/to` with the folder that holds your copy, such as `pvc-stack/.claude/skills`.

As a project skill, for one project, from the root folder of the project:

```bash
mkdir -p .claude/skills && cp -r path/to/pvc-cache-bump .claude/skills/
```

```powershell
New-Item -ItemType Directory -Force .claude\skills | Out-Null; Copy-Item -Recurse path\to\pvc-cache-bump .claude\skills\
```

Commit the folder to share the skill with everyone who works in the project.

As a personal skill, for all your projects on this computer:

```bash
mkdir -p ~/.claude/skills && cp -r path/to/pvc-cache-bump ~/.claude/skills/
```

```powershell
New-Item -ItemType Directory -Force $HOME\.claude\skills | Out-Null; Copy-Item -Recurse path\to\pvc-cache-bump $HOME\.claude\skills\
```

If `CLAUDE_CONFIG_DIR` is set, copy the folder into the `skills` folder under that directory instead of `~/.claude/skills`.

A personal skill does not load in Cowork or cloud sessions, and it wins over a project skill of the same name.

These lines are for a first install. When the folder is there already, both lines copy the new files over the old ones, and a file that the new version dropped stays. The bash line prints nothing, and the PowerShell line prints an error for each folder that exists. To update a copy, move the old `pvc-cache-bump` folder out of the skills folder, copy the new one in, then delete the old one.

## Check the install

Claude Code picks up a new skill in the running session. Type `/skills`, or ask Claude "What skills are available?", and look for `pvc-cache-bump`. If it does not show, run `/reload-skills`.

## Use

Ask in plain words, in the project that holds the site:

- "Bump the cache of the site in public/ before I upload it."
- "Check that every page of the site holds the same ?v= token."
- "I changed style.css and the live site still looks old. Fix that for the next upload."

Or type `/pvc-cache-bump`, with the site folder or what you need after it.

Claude runs a dry run before any bump and shows you what the bump would change. It writes the pages only when you asked for the bump or say yes. The skill sets no `allowed-tools` line, so each run of the script follows your permission settings.

## Output

A dry run on a site of three pages, where two pages hold older tokens and one page holds none:

```
mode: dry run, no page is written
pages: 3
token: 20261125
404.html: 2 refs stamped
about/index.html: 4 refs stamped
index.html: 3 refs stamped
foreign query: index.html: css/fonts.css?family=Inter
pages changed: 3, refs stamped: 9, foreign queries: 1, skipped: 0
stragglers: 0
```

The bump prints the same lines, with `mode: bump` as the first line. `stragglers: 0` means that every reference that can take a token holds the new one. Paths are relative to the site folder, with forward slashes on every system.

## Options

| Option | What it does |
| - | - |
| `--root SITE` | The folder of the site. Required: the script never falls back to the current folder. |
| `--dry-run` | Does everything a bump does, but writes nothing. |
| `--check` | Writes nothing. Lists the tokens that the references hold, then ends with `uniform` or `DRIFT`. Takes no `--token`. |
| `--token TOKEN` | Uses this token in place of the date. It holds 1 to 32 letters, digits, dots, dashes or underscores, and no reference of the site may hold it yet. |
| `--exclude FOLDER` | Does not read this folder. Give it once for each folder. A value with no slash is a folder name and matches at any depth. A value with a slash, a leading `./` or an end slash is a path from the root. An absolute path must point inside the root. Write each value in the letter case of the folder. A value that matches no folder is an error, and the script then reads and writes no page. |
| `--version` | Prints the version. |

With no `--dry-run` and no `--check`, the script runs the bump. It never reads these folders, in any letter case: `.git`, `.claude`, `node_modules`, `.vscode`, `__pycache__`, `.venv`, `venv`, `htmlcov` and `site-packages`, or a linked folder. When the site holds a date token later than today, the new token goes on from that date.

## Exit codes

| Code | Meaning |
| - | - |
| 0 | A bump or dry run with no problem, or a check that says `uniform`. |
| 1 | A check that says `DRIFT`, or nothing to bump. |
| 2 | A failure: the root is no folder, a wrong option, `--token` or `--exclude`, no suffix left, a skipped page or folder, or stragglers. |

The report goes to stdout and errors go to stderr. A check that skipped a page or a folder ends with `DRIFT` and exits with 2. A dry run or bump that skipped one and found no reference in the pages it read ends with `nothing to bump in the pages read` and exits with 2.

## Run the tests

From the skill folder:

```
python3 -B tests/test_cache_bump.py
```

Use `python` on a system with no `python3`, or `py -3` on Windows when that is missing too. The tests use the standard library only and make their own temp folders. One of them, `test_d13_sources_hold_no_banned_word`, checks that the script and the test file hold no word of a short list of the author. It tests nothing the script does, so a fork can delete it. A run on Windows ends with:

```
Ran 105 tests in 15.866s

OK (skipped=3)
```

The three skipped tests need POSIX file modes or the right to make a file link.

## Files

- `SKILL.md`: the steps Claude follows.
- `scripts/cache_bump.py`: the script that reads and writes the pages.
- `references/what-counts.md`: what counts as a reference, for questions about one reference.
- `tests/test_cache_bump.py`: the tests.
- `REQUIREMENTS.md`: what the skill needs.

## Changelog

- 1.1.0 (2026-11-25):
  - The script needs `--root` and never runs on the current folder by default.
  - The script reads and writes pages as bytes, so only the tokens change. Version 1.0.1 turned bytes that were not UTF-8, such as a Windows-1252 letter, into replacement characters.
  - New `--dry-run` shows what a bump would change and writes nothing. Claude runs it before every bump.
  - New `--exclude FOLDER` keeps a folder out of the run, and `--version` prints the version.
  - `.htm` pages, `.mjs` files and bare values count now. The script no longer reads a tag in a comment, a script, a style or a closed `pre` or `code` element, and `data-src` is no reference.
  - In a query with a `v` parameter, only the `v` value changes. Version 1.0.1 dropped the other parameters, such as `&lang=en`.
  - `--check` reads the references only and lists every token, every reference off the main token and every reference with no token. Version 1.0.1 counted date tokens anywhere in a page, also in images and links to other sites, and missed tokens that were not dates.
  - The script skips `.venv`, `venv`, `htmlcov` and `site-packages` as well, and it compares folder names in any letter case.
  - The script skips and lists a page saved as UTF-16 or UTF-32, a page with a NUL byte, a page that is a link, a page it cannot write and a page that changed during the run. The run then exits with 2.
  - Suffixes run from a to z, then from aa to zz. Version 1.0.1 stopped after z.
  - The token goes on from a later date that the site holds. `--token` refuses a value with spaces or quotes, and a token that the site holds already.
  - Exit codes are 0, 1 and 2 as listed above, and errors go to stderr.
  - The script writes a page to a temp file in its own folder, which then replaces the page. A failed or stopped write leaves the page as it was, and a run lists any temp file of this tool that it finds.
  - A note names each page that loads an ES module.
  - The report lines are new. See Output.
- 1.0.1 (2026-09-17): One `?v=` date token on every local CSS, JS and favicon reference in the `.html` pages, with `--check`, `--token` and a straggler count after each bump.

## License

MIT. One license covers the whole pvc-stack repo: see the `LICENSE` file at the root of https://github.com/pglbiscuite/pvc-stack.
