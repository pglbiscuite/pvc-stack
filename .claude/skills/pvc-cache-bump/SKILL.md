---
name: pvc-cache-bump
description: "Puts one fresh ?v= token on every local CSS, JS and favicon reference in the HTML pages of a static site with no build step. Then checks that it missed none, so browsers and CDNs fetch the new files after the next upload. Use when asked to bump the cache, cache bust the site, add or update the ?v= tokens, check that all pages hold the same token, or prep the deploy of a static HTML site after its CSS or JS changed. Also use when the live site still shows old styles or scripts after an upload ('I changed style.css but visitors still see the old one'). Not for CDN or Cloudflare purges, server cache headers, or build tools that fingerprint file names."
license: MIT
metadata:
  author: pvc
  version: "1.1.0"
---

# pvc-cache-bump

Put one fresh `?v=` token on every local CSS, JS and icon reference in the HTML pages of a static site. A new `?v=` value makes a new URL, so browsers and CDNs fetch the new files after the upload. The bundled script reads and writes the pages. Run it as a command; there is no need to read its source.

## Rules for the whole task

- Before any bump, run a dry run and show the user what it would change. When the user asks only about the tokens, run a check instead. Run the bump only when the user asked for the bump or says yes to it. Typing `/pvc-cache-bump`, alone or with a folder, asks for the bump.
- Pass `--root` on every run, set to the folder that gets uploaded. When the site is a folder inside a project, such as `public/`, that folder is the root. A whole project is the root only with an `--exclude` for each folder outside the site. Never use `--exclude` to leave out a part of the site: every page of the site takes the same token. When you cannot tell which folder is the site, ask.
- Read the page list of every dry run. When it names a page outside the site, such as a test report or a docs build, narrow the root or add `--exclude` before the bump.
- Let the script pick the token. Pass `--token` only with a value the user gives. When the script reports no suffix left, ask the user for one. Never pass a token the site held before: browsers and CDNs may still keep an old file under that URL.
- Never edit a page by hand to fix a straggler, a skipped page or a foreign query without telling the user first.
- The script changes the tokens in HTML pages and nothing else. It does not upload, commit, deploy or purge a cache.
- A change to a CSS, JS or icon file after the bump needs a new bump before the upload. A check that says uniform means only that every reference holds the same token.

## Run the script

```
python3 "${CLAUDE_SKILL_DIR}/scripts/cache_bump.py" --root "SITE" --dry-run
```

SITE is the site folder, as a path from the current folder or a full path. Write it with no slash or backslash at the end. In Windows PowerShell 5.1, a quoted path with a space and an end backslash takes in the next argument. If the system has no python3, run the same line with python. On Windows, if that does not run either, run it with py -3. If none of them runs, tell the user that the script needs Python 3.9 or later, and stop. The line runs in bash and in PowerShell.

- `--dry-run`: does everything a bump does and writes nothing.
- No mode flag: the bump. It writes the pages, reads them again from disk and counts stragglers.
- `--check` in place of `--dry-run`: writes nothing, lists the tokens that the references hold, and ends with `uniform` or `DRIFT`. It takes no `--token`.
- `--token TOKEN`: 1 to 32 letters, digits, dots, dashes or underscores, held by no reference of the site.
- `--exclude FOLDER`: give it once for each folder. A value with no slash is a folder name and matches at any depth. A value with a slash, a leading `./` or an end slash is a path from the root. An absolute path must point inside the root. Write each value in the letter case of the folder. A value that matches no folder the walk reaches is an error, and the script then reads and writes no page.

Without `--token`, the token is today as YYYYMMDD. When the site holds that token, the script adds a suffix: a to z, then aa to zz. When the site holds a token of that shape with a later date, the new token goes on from that date. The script reads `.html` and `.htm` pages. It never reads the folders .git, .claude, node_modules, .vscode, __pycache__, .venv, venv, htmlcov and site-packages, or a linked folder.

## Steps

1. Find the site folder. Run the dry run on it and show the user the result.
2. If the dry run exited with 0 and the user asked for the bump, run the same line without `--dry-run`. If the user did not ask for it, ask, and bump on a yes. On exit 1 or 2, follow the exit codes below before any bump.
3. Report in plain Markdown, outside a code block. Give the token, the pages changed, the refs stamped and the straggler count, and every foreign query, skipped page and note. Quote a script line where the user must act on it.

## Read the result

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

The bump prints the same lines, with `mode: bump` as the first line. A check on the same site before the bump:

```
mode: check
pages: 3
token 20261002: 6 refs
token 20261014: 1 ref
other token: about/index.html: ../css/about.css?v=20261014
no token: 404.html: css/style.css
no token: 404.html: js/app.js
foreign query: index.html: css/fonts.css?family=Inter
refs: 9, tokens: 2, no token: 2, foreign queries: 1, skipped: 0
DRIFT
```

The first token line holds the main token: the one with the most refs. On a tie it is the larger token, so a newer date or a later suffix wins. Each `other token` line is a reference off the main token. After the bump, the check prints one token line and `uniform`.

## Exit codes

- 0: a bump or dry run with no problem, or a check that says uniform. Report.
- 1: a check that says DRIFT, or `nothing to bump`. For DRIFT, show the `other token` and `no token` lines and offer the bump, which puts one token on all of them. `nothing to bump` means the root holds no page, or no page holds a local reference that can take a token. Say so and confirm the root with the user. Do not try other folders on a guess.
- 2: a failure. An `error:` line or a usage line on stderr means that the script wrote nothing. Fix the root, the `--token` or the `--exclude` value, and ask when the fix needs the user's choice. A check that skipped a page or a folder ends with DRIFT and exits with 2. A dry run or bump that skipped one and found no reference in the pages it read ends with `nothing to bump in the pages read`. For `skipped:` and `straggler:` lines, see below.

## Skipped pages and stragglers

The end of a dry run on a site with a read-only page and a page saved as UTF-16:

```
skipped: contact.html: could not be written: the page is read-only
skipped: print/old.html: UTF-16 byte order mark
pages changed: 1, refs stamped: 2, foreign queries: 0, skipped: 2
stragglers: 1
straggler: contact.html: css/style.css?v=20261002
```

A bump prints the same lines. It writes every other page and exits with 2, so the site is not uniform until the user clears the cause. After a dry run with a skipped page, do not bump. Bump once the user has cleared the cause, or says to go on without that page. A `skipped:` line names a page, or a folder that ends in `/`, with its reason. Tell the user each one and what clears it:

- `UTF-16 byte order mark` or `UTF-32 byte order mark`: save the page as UTF-8.
- `NUL byte`: the file may not be a text page. Ask the user.
- `the page is a link`: run on the folder that holds the real file, or ask.
- `could not be written: the page is read-only` or `its folder is read-only`: clear the read-only flag.
- `could not be written: the page is gone` or `the page changed during the run`: a program deleted or saved the page while the script ran. Run the dry run again.
- `could not be read: ...` or `could not be written: ...`: another program may hold the page open, or the user lacks the right to the page or its folder. Ask the user. A dry run may not see a page that another program holds open, or a folder that forbids new files.
- A line that ends with `Its temp file NAME stays`: tell the user to delete that file in the folder of the page before the upload.

A `straggler:` line is a reference that does not hold the new token after the run. A page that the script could not write gives one for each such reference. Never call the site ready while the report lists a straggler. Once the user has cleared the cause, run the dry run and the bump again: the next token, such as `20261125a`, goes on every page.

## Other lines

- `foreign query: PAGE: URL`: a local reference whose query has no `v` parameter. It keeps its URL, so a changed file under it can stay cached. Tell the user. With a yes, add a `v` parameter by hand, such as `css/fonts.css?family=Inter&v=1`. The bump then updates it like any other reference.
- `note: PAGE loads an ES module. ...`: the files that JS or CSS files import keep their old URLs. Tell the user that this tool cannot version them.
- `note: the site holds a later date than today: ...`: tell the user that the new token goes on from that date.
- `note: PATH is a temp file of this tool. ...`: an earlier run left this file. Tell the user to delete it before the upload, and delete it only with a yes.
- Name the limits that apply. The script does not version `@import`, `url()` or `import` lines inside CSS and JS files. It does not version `srcset`, inline styles, or pages that a build tool makes. It leaves a `link` or `script` tag in a closed `pre` or `code` element alone, though a browser loads it.

Read [references/what-counts.md](references/what-counts.md) when the user asks why the script stamped a reference or left it.
