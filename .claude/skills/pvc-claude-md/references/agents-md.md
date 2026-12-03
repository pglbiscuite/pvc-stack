<!-- SPDX-License-Identifier: MIT -->

# AGENTS.md Beside CLAUDE.md

Read this when Step 1 finds an `AGENTS.md`, and before a first `CLAUDE.md` or `CLAUDE.local.md` is written in a project that has one. An `AGENTS.md` that Step 1 left out does not count: it starts none of these steps.

## When Claude Code reads AGENTS.md

These are the conditions of the Claude Code docs (the page on CLAUDE.md and memory, part AGENTS.md):

- Claude Code reads `AGENTS.md` by default, from v2.1.277 on, and only while no file that counts sits in the working folder or in any folder above it.
- These files count, so Claude Code reads them instead of `AGENTS.md`: a `CLAUDE.md`, a `.claude/CLAUDE.md` or a `CLAUDE.local.md`. A folder above the start folder of Step 1 counts too, and Step 1 does not search there.
- These files do not count, and keep loading beside `AGENTS.md`: the user's own `~/.claude/CLAUDE.md`, the organization's managed `CLAUDE.md`, and the files under `.claude/rules/`.
- In these sessions Claude Code reads `CLAUDE.md` files only: a version before v2.1.277, the built-in plugin that reads `AGENTS.md` turned off with `/plugin`, and in some cases the first session after an upgrade from v2.1.276 or earlier. Before v2.1.281 the same holds for some sessions, such as those on Amazon Bedrock or with telemetry disabled.
- The `/config` setting **Project instructions** changes the default: with `claude-md-and-agents-md` Claude Code reads both kinds of file, and with `claude-md` or `managed-only` it reads no `AGENTS.md`.

So the search of Step 1 cannot show whether `AGENTS.md` loads in this session. Do not tell the user that it loads, or that it does not load, from the search alone. Say what the default is, and ask the user to run `/memory` and to look for the path of `AGENTS.md` in the list. Claude Code v2.1.280 or later lists it there; on an older version the user asks Claude what its project instructions say.

## When Step 1 finds an AGENTS.md

With `AGENTS.md` and no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the folder or above it, Claude Code reads `AGENTS.md` as the project instructions by default. Say that this is the default, ask the user to confirm it with `/memory`, and offer to audit `AGENTS.md` on the same four pillars. Offer a new `CLAUDE.md` only with the import of `AGENTS.md` as its first line, since any other first `CLAUDE.md` stops `AGENTS.md` from loading; the last part of this file gives the import line. With both, and no such import in the `CLAUDE.md`, note that `AGENTS.md` does not load by default, and offer the import line as the first line of the `CLAUDE.md` next to `AGENTS.md`.

A `CLAUDE.md` that is a link to that `AGENTS.md` counts as a `CLAUDE.md`, and it needs no import: Claude Code reads the content once through the link (same page, parts Remove an earlier AGENTS.md workaround and Share one file with other coding tools). Offer no import line for it. Propose every edit for `AGENTS.md`, the target, since the Edit and Write tools refuse to write through a link.

## Before a first CLAUDE.md or CLAUDE.local.md

By default, Claude Code reads `AGENTS.md` as the project instructions only while no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` sits in the working folder or above it, so in a project that relies on `AGENTS.md`, the first such file stops that. Tell the user before that first write, and keep `AGENTS.md` loaded. Put a new `CLAUDE.md` next to `AGENTS.md` and make its first line the import: the at sign with `AGENTS.md` right after it, no space. For a `CLAUDE.local.md` alone, point to the `/config` setting **Project instructions** with the value `claude-md-and-agents-md`. Say that this setting covers every project, unless it comes from a `--settings` file given for one launch: Claude Code reads it from the user's settings, a `--settings` file or managed settings, and ignores it in the settings files of a project. Set in `/config`, it holds in every new session.
