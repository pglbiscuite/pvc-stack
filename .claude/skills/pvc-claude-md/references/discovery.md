<!-- SPDX-License-Identifier: MIT -->

# Discovery

Read this at the start of Step 1, before any search. It holds the search command, what its lines print, the Glob and Grep form for a session with no Bash, and what Claude Code does with links. The rules of the search are in SKILL.md.

## The command

The shell commands below are for Bash. Run the block as it stands, from the working folder of the session. It changes no file.

```bash
root=$(git rev-parse --show-toplevel 2>/dev/null)
noproject() { f=${root:-$PWD}; (cd -P "${HOME:-/}" && until [ . -ef "$f" ]; do [ ! . -ef .. ] && cd -P .. || exit 1; done) >/dev/null 2>&1 || case $OSTYPE:$f in *:/|*:/mnt/?|msys:/?) ;; *) false;; esac; }
noproject && root=
echo "repository root: ${root:-none}, working folder: $PWD"
noproject && echo "stop: no project folder"
noproject || (pre=$(git rev-parse --show-prefix 2>/dev/null); cd "${root:-.}" || exit; s=$PWD
  target() { case $1 in */.claude) return 1;; esac; l=$(readlink "$1" 2>/dev/null) || return 1; case $l in *\\*) return 1;; /*) t=;; *) t=${1%/*};; esac; up=1
    while [ -n "$l" ]; do c=${l%%/*}; case $l in */*) l=${l#*/};; *) l=;; esac
      case $c in ''|.) ;; ..) [ -n "$up" ] && [ -n "$t" ] || return 1; t=${t%/*}; case $t/ in "$s"/*) ;; *) return 1;; esac;; *) t=$t/$c; up=;; esac; done
    case $t/ in "$s"/?*) ;; *) return 1;; esac; x=$s; r=${t#"$s"/}
    while [ -n "$r" ]; do x=$x/${r%%/*}; case $r in */*) r=${r#*/};; *) r=;; esac; [ ! -L "$x" ] || return 1; done; }
  left_out() { [ -n "$root" ] || return 1; h=/${1#"$s"/}; case $h in */CLAUDE.local.md|*/LABS.local.md) return 1;; esac
    h=${h%/*}/; case $h in */.claude/*) h=${h%%/.claude/*}/;; esac; case /$pre in "$h"*) return 1;; esac
    git check-ignore -q -- "${1#"$s"/}" 2>/dev/null && printf 'left out, git ignores it: %s\n' "$1"; }
  find "$s" \( -name node_modules -o -name .git -o -path "*/.claude/worktrees" -o -path "$HOME/.claude*" -o -path "${CLAUDE_CONFIG_DIR:-}" \) -prune -o \( -type f -o -type l \) \( -name "CLAUDE.md" -o -name "LABS.md" -o -name "CLAUDE.local.md" -o -name "LABS.local.md" -o -name "AGENTS.md" -o -path "*/.claude/rules/*.md" \) -print -o -type l \( -name .claude -o -path "*/.claude/rules" -o -path "*/.claude/rules/*" \) -print 2>/dev/null | while IFS= read -r p; do
    if [ ! -L "$p" ]; then left_out "$p" || printf '%s\n' "$p"; continue; fi
    if ! target "$p"; then printf 'link, not read: %s\n' "$p"
    elif [ -d "$t" ]; then case ${p%/*}/ in "$t"/*) printf 'link, not read: %s\n' "$p";; *)
      left_out "$p" || { printf 'link: %s points to %s\n' "$p" "$t"
        find "$t" \( -name node_modules -o -name .git \) -prune -o \( -type f -name "*.md" -o -type l \) -print 2>/dev/null | while IFS= read -r q; do
          if [ -L "$q" ]; then printf 'link, not read: %s\n' "$q"; else printf '%s\n' "$q"; fi; done; };; esac
    elif [ -f "$t" ]; then case $p in *.md) left_out "$p" || printf 'link: %s points to %s\n' "$p" "$t";; esac
    else printf 'link, not read: %s\n' "$p"; fi
  done
  for j in .claude/settings.json .claude/settings.local.json; do
    if [ ! -L .claude ] && [ ! -L "$j" ] && [ -f "$j" ]; then v=$(tr -d '\r\n' < "$j" | sed -n 's|.*\("claudeMdExcludes"[[:space:]]*:[[:space:]]*\[\([[:space:]]*"[^"]*"[[:space:]]*,*\)*[[:space:]]*]\).*|\1|p'); [ -z "$v" ] || printf '%s: %s\n' "$j" "$v"; fi
  done)
```

## What its lines print

The user's home folder, a folder above it, a drive root and the root of the file system are no project (SKILL.md, Step 1). The first lines say where the search starts:

- `repository root: <path or none>, working folder: <path>` always comes first. With `repository root: none` the search starts at the working folder: git names no root, or names one of those. No file is checked against git then.
- `stop: no project folder` ends the output. With a `stop` line the working folder is one of those too: tell the user that it is no project, ask which project folder to audit, and run this step from that folder.

The other lines are the result of the search:

- A line that holds only a path is a file of the project.
- `link: <path> points to <target>` is a link whose target lies inside the start folder. A linked file is a file of the project: read it, and audit its content once when the search lists the target too. For a linked rules folder, the path lines inside its target are its rule files.
- `link, not read: <path>` is a link that the search did not follow. Name each one in the report with the words not read, and open or list nothing behind it.
- `left out, git ignores it: <path>` is an instruction file or a link that git ignores and that lies in a subfolder. The check runs with a repository root only. It never runs on a file that stays in by the rule of SKILL.md: a file of the working folder, of a folder above it up to the start folder or of the `.claude` folder of one of those, and a `CLAUDE.local.md` or `LABS.local.md`. The command reads where the working folder lies below the repository root from `git rev-parse --show-prefix`. The check never runs on the rule files behind a rules link either: they follow the link, so a link that is left out hides them and a link that is listed lists them.
- `<settings file>: "claudeMdExcludes": [...]` is that one key from `.claude/settings.json` or `.claude/settings.local.json` of the start folder. The command prints no other value of those files, and it reads no settings file that is a link or that lies behind a linked `.claude` folder. It does not apply the patterns: the next part says how.

For a link, the command reads its text with `readlink` and tests no path outside the start folder. It follows a link only when that text, read as a path, stays inside the start folder, passes no second link and leads to a file or folder that exists. Every other link gets the `not read` line: a target outside the start folder, a link behind a link, a loop of links, a `.claude` folder that is a link, a link inside a linked rules folder, and a text that holds a backslash or steps up with `..` after a named part. A link with an absolute text counts as inside only when the text starts with the start folder as the listed paths spell it. Where `readlink` is missing, every link gets the `not read` line.

In shell output and in Glob or Grep results, only the part of a path below the start folder decides what is skipped. Say which worktrees were skipped with the names from a listing of `.claude/worktrees/` in the start folder.

## Files that are left out

The `claudeMdExcludes` patterns are globs that Claude Code matches against absolute file paths (Claude Code docs, the page on CLAUDE.md and memory, part Exclude specific CLAUDE.md files). Leave out each listed file that a pattern matches: a `CLAUDE.md`, a `CLAUDE.local.md`, an `AGENTS.md` or a rule file. For a rule file behind a link, a pattern that matches one of its two paths, the path under `.claude/rules/` or the link target, leaves it out.

Claude Code also takes this key from the user's settings and from managed settings, and it merges the lists. Those settings are not read here, so the report says that they were not read.

Claude Code reads the shared `.claude/settings.json` from the working folder of the session, and it can keep `.claude/settings.local.json` in another folder than that one, such as the repository root (Claude Code docs, the page Settings files and precedence, part Where Claude Code keeps the local file in a git repository). So in a session started in a subfolder or in a worktree, Claude Code can read other settings files than the two of the start folder. The report names the settings files that were read here.

By default Claude Code loads every `CLAUDE.md` it finds (settings reference, `claudeMdExcludes`), and the docs name no exception for a file that git ignores. So such a file can still load in a session, and the report line can name `claudeMdExcludes` as the setting that skips it.

## With no Bash: the Glob and Grep form

In a session with no Bash, use the Glob and Grep tools instead, with the start folder of Step 1 as `path`, the same file names (`**/.claude/rules/**/*.md` for the rule files) and the same skipped folders. Glob returns at most 100 files, so with Glob, search one file name at a time, drop paths under `node_modules`, `.git` or `.claude/worktrees` below the start folder and under a user config folder, and narrow the pattern when the result says it was cut.

For Glob, take the start folder or the stop from the first five lines, or from `git rev-parse --show-toplevel` in PowerShell with the same rules; with no shell, it is the working folder, with the same stop.

Glob does not do the rest of the command. Do these three checks by hand:

1. **Files that git ignores.** By default Glob lists them beside the others. With a repository root, run `git -C "<start folder>" check-ignore -- <paths>` in PowerShell, with the paths that Glob found, each relative to the start folder. It prints the ones that git ignores, and exit code 1 with no output means that it ignores none. When it stops with an error that names one path, such as a path inside a submodule, run it again without that path. Leave out the files that it prints, apart from the ones that stay in by the rule of SKILL.md: the files of the working folder, of each folder above it up to the start folder and of the `.claude` folders of those, and every `CLAUDE.local.md` and `LABS.local.md`. Do not run it on the rule files that check 3 reads behind a rules link: they follow their link. With no shell, say in the report that ignored files could not be told apart.
2. **`claudeMdExcludes`.** Do check 3 first, and read no settings file that is a link or that lies behind a linked `.claude` folder. In PowerShell, run `try { (Get-Content -Raw .claude/settings.json -ErrorAction Stop | ConvertFrom-Json).claudeMdExcludes } catch { 'not read' }` in the start folder, and the same line for `.claude/settings.local.json`. Each prints that one key, nothing, or the words not read, and no other value: Windows PowerShell 5.1 can put the whole file into the error for a file that is not valid JSON, so keep the try and catch. Not read means that the file is missing or is not valid JSON. With no shell, use Grep with the pattern `claudeMdExcludes` and each of the two files as `path`: its default output mode prints file paths only. When a file matches, say in the report that it sets the key and that the patterns were not read.
3. **Links.** The Claude Code docs do not say how Glob treats a link. In PowerShell, `Get-ChildItem -Force <folder> | Where-Object LinkType | Select-Object FullName, LinkType, Target` lists the links that lie directly in a folder, each with its target, and follows none. Run it on the start folder. Run it on `.claude`, and then on `.claude\rules`, when that folder exists and the run before did not show it as a link. A link named `CLAUDE.md`, `CLAUDE.local.md` or `AGENTS.md` and a link in `.claude\rules` count when the target lies inside the start folder: read the linked file, or search the target folder for `*.md` with Glob. For any other target, and for a `.claude` folder that is a link, name the link in the report with the words not read. With no shell, say in the report that links were not checked.

## What Claude Code does with links

These points come from the Claude Code docs, the page on CLAUDE.md and memory.

- A `CLAUDE.md` that is a link to `AGENTS.md` is a working `CLAUDE.md`: Claude reads the content through the link, and reads it once (parts Share one file with other coding tools and Remove an earlier AGENTS.md workaround).
- The Edit and Write tools refuse to write through a link, and the refusal points Claude to the target. So propose every edit for the target of a link, never for the link.
- On Windows, Git checks a committed link out as a plain text file unless `core.symlinks` is on, which leaves a `CLAUDE.md` of one line in place of the instructions. When a `CLAUDE.md` holds only the path of another file, say in the report that it may be such a link. The docs give the `@AGENTS.md` import as the form to use on Windows.
- The `.claude/rules/` folder supports links to a rule file and to a folder of rules, and Claude Code detects a loop of links (part Share rules across projects with symlinks).
- Claude Code treats a rules link whose target is outside the working directory like an external import. The linked rules do not load until the user approves external imports for the project, and after that only the ones with no `paths` field load. So a rules link with a `not read` line may still load in a session.
- Claude Code does not follow a `CLAUDE.md` link or a rules link to a network path, such as a UNC share, since a lookup of such a path can contact the host it names. The command looks up no target outside the start folder for the same reason.
