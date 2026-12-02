#!/usr/bin/env python3
"""Check a Claude Code skill folder for faults that stop it loading, triggering or running.

It also warns when the skill saves or sends content and no line of SKILL.md or references/
keeps secrets out of it, and when the skill has a name that Claude Code uses.

Usage:
  python3 validate_skill.py FOLDER [FOLDER ...] [--json]
  python3 validate_skill.py --selftest

FOLDER is a skill folder (the one that holds SKILL.md), its SKILL.md file, or a folder
of skill folders such as .claude/skills. Use python where python3 is not found.

Exit codes: 0 no error, 1 at least one error, 2 a wrong call (an unknown option, a path
that does not exist, or no SKILL.md found).

--json prints the same report as JSON, with text outside ASCII escaped, for a console
that does not show UTF-8.

Standard library only, Python 3.9 or later. When PyYAML is there it reads the
frontmatter; otherwise a built-in reader covers the YAML that skill frontmatter uses.
"""

import io
import json
import os
import re
import shutil
import sys
import tempfile
import warnings

VERSION = "0.1.3"

# Every field the Claude Code skills page documents (2026-11-25).
KNOWN_FIELDS = (
    "name", "description", "when_to_use", "argument-hint", "arguments",
    "disable-model-invocation", "user-invocable", "allowed-tools", "disallowed-tools",
    "model", "effort", "context", "agent", "background", "hooks", "paths", "shell",
    "metadata", "license", "compatibility",
)
RESERVED_WORDS = ("anthropic", "claude")
# The names that Claude Code uses, as of 2026-12-02, from two pages of the Claude Code docs: the command
# table of the commands page (https://code.claude.com/docs/en/commands) and the skills page
# (https://code.claude.com/docs/en/skills), parts "Resolve skills that share a name" and "Run your checks
# before each commit". Update the names and the date together.
#   bundled     the rows of the command table marked Skill, without the names of the last two groups
#   built-in    the other rows of the command table
#   commit      the names that the commit instructions of Claude Code look for; both are bundled skills too
#   not-loaded  the names that do not load where the `/ship` command is available
# Left out, since the two pages do not say what a skill of yours with such a name does: aliases, removed
# commands, the bundled workflow and the skill of a built-in plugin.
# The last group is written as code spans, which the code strips, since a prose linter reads this file.
CLAUDE_CODE_NAMES = {
    "bundled": (
        "artifact-capabilities", "artifact-diagramming", "batch", "claude-api", "claude-approvals",
        "claude-in-chrome", "code-review", "dataviz", "debug", "design", "design-sync", "doctor",
        "fewer-permission-prompts", "loop", "motion", "run", "run-skill-generator", "slides",
        "update-config", "whiteboard", "workflow-authoring",
    ),
    "built-in": (
        "add-dir", "advisor", "agents", "artifacts", "auto-mode-setup", "autocompact", "autofix-pr",
        "background", "branch", "btw", "bug", "cd", "chrome", "clear", "color", "compact", "config",
        "context", "copy", "design-login", "desktop", "diff", "effort", "exit", "export", "fast",
        "feedback", "focus", "fork", "goal", "heapdump", "help", "hooks", "ide", "import", "init",
        "insights", "install-github-app", "install-slack-app", "keybindings", "list-agents", "login",
        "logout", "mcp", "memory", "mobile", "model", "output-style", "passes", "permissions", "plan",
        "plugin", "powerup", "privacy-settings", "radio", "rate-limit-options", "recap", "release-notes",
        "reload-plugins", "reload-skills", "remote-control", "remote-env", "rename", "restart", "resume",
        "rewind", "sandbox", "schedule", "scroll-speed", "security-review", "setup-bedrock", "setup-vertex",
        "skill-doctor", "skills", "status", "statusline", "stickers", "stop", "subtask", "tasks",
        "team-onboarding", "teleport", "terminal-setup", "theme", "tui", "upgrade", "usage",
        "usage-credits", "voice", "web-setup", "workflows",
    ),
    "commit": ("verify", "simplify"),
    "not-loaded": tuple("`ship` `ship-local` `steward`".replace("`", "").split()),
}
AUTHORING_HEADINGS = (
    "when to use", "when to use this skill", "when to use it",
    "when not to use", "when not to use this skill", "when not to use it",
    "trigger examples", "trigger phrases", "triggers", "example triggers", "trigger tests",
    "should trigger", "should trigger on", "should not trigger", "should not trigger on",
    "output rubric", "rubric", "report checklist", "installation", "sources",
    "test notes", "testing notes", "maintenance",
)
SHELL_TOOLS = ("Bash", "PowerShell")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
READ_TOOLS = ("Read", "Grep", "Glob")
# A rule that names one of these programs with any arguments after it runs any code or
# any subcommand, so it grants about as much as a bare Bash.
BROAD_PROGRAMS = (
    "python", "python3", "py", "node", "deno", "bun", "ruby", "perl", "php",
    "bash", "sh", "zsh", "fish", "pwsh", "powershell", "cmd", "env", "xargs",
    "git", "gh", "npm", "npx", "pnpm", "yarn", "docker",
)
UNSCOPED_PATHS = ("/**", "//**", "~/**", "./**", "**", "**/*", "*")
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
WHEN_RE = re.compile(
    r"(?i)\b(when|whenever|trigger|triggers|asked|asks|requests?|if the user|for questions)\b"
    r"|\buse (it|this|this skill)?\s*(for|to|on|after|before|if|in)\b")
# Trigger text tied to an action that happens in almost every task. A qualifier that narrows it,
# such as "files in locales/" or "every edit to a locale file", keeps it from matching; "in this
# repo" does not narrow it.
_UNSCOPED = (r"(?!\s+(?:in|under|inside|of|from|to|named|matching|about|that|which|with|for|on|involving)"
             r"\s+(?!(?:this|the|any|all|every|our|your)\s+(?:repo|repository|project|codebase|folder|"
             r"directory|workspace)\b))")
BROAD_RE = re.compile(
    r"(?i)\b(whenever|every time|each time|any ?time)\s+(you|claude|the user|someone)?\s*"
    r"(create|creates|edit|edits|write|writes|change|changes|modify|modifies|generate|generates|"
    r"touch|touches|open|opens|read|reads|save|saves)\b[^.;]{0,40}?\b(files?|code)\b" + _UNSCOPED +
    r"|\b(for|on|in|before|after)\s+(every|any|all)\s+(tasks?|requests?|prompts?|conversations?|edits?|files?)\b"
    + _UNSCOPED)
# The characters PyYAML refuses anywhere in a YAML stream.
NON_PRINTABLE = re.compile("[^\x09\x0A\x0D\x20-\x7E\x85\xA0-\ud7ff\ue000-\ufffd\U00010000-\U0010FFFF]")
# Characters YAML reads as line breaks, besides CR and LF.
YAML_BREAKS = re.compile("[\x85\u2028\u2029]")


# ---------------------------------------------------------------- YAML reading

class YamlError(Exception):
    """The frontmatter is not valid YAML. line is 0-based inside the frontmatter block."""

    def __init__(self, message, line, hint=None):
        Exception.__init__(self, message)
        self.message = message
        self.line = line
        self.hint = hint


class YamlUnsupported(YamlError):
    """YAML that the built-in reader does not handle."""


_NULLS = ("", "~", "null", "Null", "NULL")
_TRUE = ("yes", "Yes", "YES", "true", "True", "TRUE", "on", "On", "ON")
_FALSE = ("no", "No", "NO", "false", "False", "FALSE", "off", "Off", "OFF")
_INT = re.compile(r"^[-+]?(0|[1-9][0-9_]*)$")
_OCT = re.compile(r"^[-+]?0[0-7_]+$")
_HEX = re.compile(r"^[-+]?0x[0-9a-fA-F_]+$")
_FLOAT = re.compile(r"^[-+]?([0-9][0-9_]*)?\.[0-9_]*([eE][-+][0-9]+)?$")
_ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v",
            "f": "\f", "r": "\r", "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\",
            "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029"}
_HEX_LEN = {"x": 2, "u": 4, "U": 8}


def _resolve(text):
    """Give an unquoted value the type a YAML 1.1 reader gives it."""
    if text in _NULLS:
        return None
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    try:
        if _INT.match(text):
            return int(text.replace("_", ""))
        if _OCT.match(text):
            return int(text.replace("_", ""), 8)
        if _HEX.match(text):
            return int(text.replace("_", ""), 16)
        if _FLOAT.match(text) and re.search(r"[0-9]", text):
            return float(text.replace("_", ""))
    except ValueError:
        pass
    return text


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def yaml_lines(text):
    """Split text into lines the way YAML does, with U+0085, U+2028 and U+2029 as breaks too.
    Returns (lines, orig), where orig maps each line to its line in the file."""
    lines, orig = [], []
    for n, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n")):
        for part in YAML_BREAKS.split(line):
            lines.append(part)
            orig.append(n)
    return lines, orig


def _file_line(text, line):
    """Turn a YAML line number into a line number of the file."""
    if line is None:
        return None
    orig = yaml_lines(text)[1]
    return orig[min(line, len(orig) - 1)] if orig else None


def _fold(lines):
    """Fold the lines of a '>' block value the way YAML does."""
    out = []
    blanks = 0
    prev_spaced = None
    for line in lines:
        if line == "":
            blanks += 1
            continue
        spaced = line[:1] in (" ", "\t")
        if out:
            if not spaced and not prev_spaced:
                out.append(" " if blanks == 0 else "\n" * blanks)
            else:
                out.append("\n" * (blanks + 1))
        elif blanks:
            out.append("\n" * blanks)
        out.append(line)
        prev_spaced = spaced
        blanks = 0
    return "".join(out)


class _Flow(object):
    """Reads one bracketed value, such as [Read, Grep] or {author: me}, from one string."""

    def __init__(self, text, line):
        self.s = text
        self.p = 0
        self.line = line

    def _ws(self):
        while self.p < len(self.s) and self.s[self.p] in " \t":
            self.p += 1

    def _peek(self):
        return self.s[self.p:self.p + 1]

    def node(self):
        self._ws()
        c = self._peek()
        if c == "[":
            return self._seq()
        if c == "{":
            return self._map()
        if c in ("'", '"'):
            return self.quoted()
        if c in ("&", "!", "*"):
            raise YamlUnsupported("an anchor, tag or alias inside brackets", self.line)
        return self._plain()

    def _node_or_none(self):
        self._ws()
        if self._peek() in (",", "]", "}", ""):
            return None
        return self.node()

    def _seq(self):
        self.p += 1
        items = []
        while True:
            self._ws()
            c = self._peek()
            if c == "":
                raise YamlError("a bracket is not closed", self.line, "flow")
            if c == "]":
                self.p += 1
                return items
            item = self.node()
            self._ws()
            if self._peek() == ":":
                self.p += 1
                value = self._node_or_none()
                self._hashable(item)
                item = {item: value}
                self._ws()
            items.append(item)
            c = self._peek()
            if c == ",":
                self.p += 1
                continue
            if c == "]":
                self.p += 1
                return items
            raise YamlError("expected ',' or ']' inside brackets", self.line, "flow")

    def _map(self):
        self.p += 1
        result = {}
        while True:
            self._ws()
            c = self._peek()
            if c == "":
                raise YamlError("a brace is not closed", self.line, "flow")
            if c == "}":
                self.p += 1
                return result
            key = self.node()
            self._hashable(key)
            self._ws()
            value = None
            if self._peek() == ":":
                self.p += 1
                value = self._node_or_none()
            result[key] = value
            self._ws()
            c = self._peek()
            if c == ",":
                self.p += 1
                continue
            if c == "}":
                self.p += 1
                return result
            raise YamlError("expected ',' or '}' inside braces", self.line, "flow")

    def _hashable(self, key):
        if isinstance(key, (dict, list)):
            raise YamlUnsupported("a list or map used as a key", self.line)

    def quoted(self):
        q = self.s[self.p]
        self.p += 1
        out = []
        while self.p < len(self.s):
            c = self.s[self.p]
            if q == "'" and c == "'":
                if self.s[self.p + 1:self.p + 2] == "'":
                    out.append("'")
                    self.p += 2
                    continue
                self.p += 1
                return "".join(out)
            if q == '"' and c == '"':
                self.p += 1
                return "".join(out)
            if q == '"' and c == "\\":
                e = self.s[self.p + 1:self.p + 2]
                if e in _ESCAPES:
                    out.append(_ESCAPES[e])
                    self.p += 2
                    continue
                if e in _HEX_LEN:
                    h = self.s[self.p + 2:self.p + 2 + _HEX_LEN[e]]
                    if len(h) != _HEX_LEN[e] or not re.match(r"^[0-9a-fA-F]+$", h):
                        raise YamlError("a bad escape in a double-quoted value", self.line, "quote")
                    out.append(chr(int(h, 16)))
                    self.p += 2 + len(h)
                    continue
                raise YamlError("an unknown escape in a double-quoted value", self.line, "quote")
            out.append(c)
            self.p += 1
        raise YamlError("a quoted value is not closed", self.line, "quote")

    def _plain(self):
        start = self.p
        while self.p < len(self.s):
            c = self.s[self.p]
            if c in ",[]{}":
                break
            if c == ":" and self.s[self.p + 1:self.p + 2] in ("", " ", ",", "[", "]", "{", "}"):
                break
            self.p += 1
        return _resolve(self.s[start:self.p].strip())


class _Reader(object):
    """A small YAML reader for skill frontmatter: block maps and lists, plain, quoted,
    block and bracketed values. It refuses what it cannot read instead of guessing."""

    def __init__(self, text):
        self.lines, self.orig = yaml_lines(text)
        self.n = len(self.lines)

    def load(self):
        i = self._skip(0)
        if i is None:
            return None
        self._no_tab_indent(i)
        ind = _indent(self.lines[i])
        body = self.lines[i][ind:]
        if body[:2] == "- " or body == "-":
            value, nxt = self._seq(i, ind)
        elif self._key(body, i) is not None:
            value, nxt = self._map(i, ind)
        else:
            value, nxt = self._node(i, -1, ind)
        j = self._skip(nxt)
        if j is not None:
            raise YamlError("text where no more data was expected", j)
        return value

    def _skip(self, i):
        while i < self.n:
            s = self.lines[i].strip(" \t")
            if s and not s.startswith("#"):
                return i
            i += 1
        return None

    def _no_tab_indent(self, i):
        line = self.lines[i]
        lead = line[:len(line) - len(line.lstrip(" \t"))]
        if "\t" in lead:
            raise YamlError("a tab is used to indent; YAML allows only spaces there", i, "tab")

    def _key(self, body, i):
        if body[:1] in ("'", '"'):
            f = _Flow(body, i)
            try:
                text = f.quoted()
            except YamlError:
                return None
            m = re.match(r"[ ]*:(?=[ \t]|$)", body[f.p:])
            if not m:
                return None
            return text, body[f.p + m.end():]
        if body[:2] == "? " or body == "?":
            raise YamlUnsupported("a complex key ('? ')", i)
        if body[:1] in ("&", "*", "!", "[", "{", "|", ">", "%", "@", "`"):
            return None
        for p, c in enumerate(body):
            if c == "#" and p > 0 and body[p - 1] in " \t":
                return None
            if c == ":" and (p + 1 == len(body) or body[p + 1] in " \t"):
                key = body[:p].rstrip(" ")
                if not key:
                    return None
                return key, body[p + 1:]
        return None

    def _map(self, i, ind):
        result = {}
        while True:
            j = self._skip(i)
            if j is None:
                return result, self.n
            line = self.lines[j]
            k = _indent(line)
            if k < ind:
                return result, j
            self._no_tab_indent(j)
            if k > ind:
                raise YamlError("this line is indented more than the keys around it", j)
            body = line[ind:]
            if body[:2] == "- " or body == "-":
                raise YamlError("a list item where a 'key: value' line was expected", j)
            kv = self._key(body, j)
            if kv is None:
                raise YamlError("this line is not a 'key: value' line", j, "nokey")
            key, rest = kv
            value, i = self._value(j, ind, rest, len(line) - len(rest))
            result[key] = value

    def _value(self, j, ind, rest, col):
        stripped = rest.lstrip(" ")
        col += len(rest) - len(stripped)
        if stripped[:1] == "\t":
            raise YamlError("a tab after the colon; use a space", j, "tab")
        if stripped == "" or stripped[:1] == "#":
            return self._below(j, ind, True)
        return self._node(j, ind, col)

    def _below(self, j, ind, compact):
        k = self._skip(j + 1)
        if k is None:
            return None, j + 1
        line = self.lines[k]
        kind = _indent(line)
        body = line[kind:]
        item = body[:2] == "- " or body == "-"
        if kind > ind:
            self._no_tab_indent(k)
            if item:
                return self._seq(k, kind)
            if self._key(body, k) is not None:
                return self._map(k, kind)
            return self._node(k, ind, kind)
        if compact and kind == ind and item:
            return self._seq(k, kind)
        return None, j + 1

    def _seq(self, i, ind):
        items = []
        while True:
            j = self._skip(i)
            if j is None:
                return items, self.n
            line = self.lines[j]
            k = _indent(line)
            if k < ind:
                return items, j
            self._no_tab_indent(j)
            if k > ind:
                raise YamlError("this line is indented more than the list items around it", j)
            body = line[ind:]
            if not (body[:2] == "- " or body == "-"):
                return items, j
            rest = body[1:]
            r = rest.lstrip(" ")
            col = ind + 1 + (len(rest) - len(r))
            if r[:1] == "\t":
                raise YamlError("a tab after a list dash; use a space", j, "tab")
            if r == "" or r[:1] == "#":
                value, i = self._below(j, ind, False)
            elif r[:2] == "- " or r == "-":
                raise YamlUnsupported("a list inside a list on one line", j)
            elif r[:1] not in ("'", '"', "[", "{", "|", ">") and self._key(r, j) is not None:
                self.lines[j] = " " * col + line[col:]
                value, i = self._map(j, col)
            else:
                value, i = self._node(j, ind, col)
            items.append(value)

    def _node(self, j, ind, col):
        text = self.lines[j][col:]
        c = text[:1]
        if c in ('"', "'"):
            return self._quoted(j, col)
        if c in ("|", ">"):
            return self._block(j, ind, text)
        if c in ("[", "{"):
            return self._flow(j, col)
        if c in ("&", "!"):
            raise YamlUnsupported("an anchor or tag ('%s')" % c, j)
        if c == "*":
            raise YamlError("'*' starts an alias here; quote the value", j, "indicator")
        if c in ("%", "@", "`", ",", "]", "}"):
            raise YamlError("'%s' cannot start an unquoted value; quote the value" % c, j, "indicator")
        if c in ("-", "?", ":") and (len(text) == 1 or text[1] in " \t"):
            raise YamlError("'%s' and a space cannot start an unquoted value; quote the value" % c,
                            j, "indicator")
        return self._plain(j, ind, col)

    def _segment(self, text, i):
        """One line of an unquoted value: (text, ended by a comment)."""
        for p, c in enumerate(text):
            if c == "\t":
                raise YamlError("a tab inside an unquoted value; quote the value", i, "tab")
            if c == "#" and p > 0 and text[p - 1] == " ":
                return text[:p].rstrip(" "), True
            if c == ":" and (p + 1 == len(text) or text[p + 1] == " "):
                raise YamlError("': ' inside an unquoted value; quote the whole value", i, "colon")
        return text.rstrip(" "), False

    def _plain(self, j, ind, col):
        seg, ended = self._segment(self.lines[j][col:], j)
        parts = [seg]
        i = j + 1
        blanks = 0
        while not ended and i < self.n:
            line = self.lines[i]
            if line.strip(" \t") == "":
                blanks += 1
                i += 1
                continue
            k = _indent(line)
            if k <= ind:
                break
            self._no_tab_indent(i)
            s = line[k:]
            if s.startswith("#"):
                ended = True
                i += 1
                break
            seg, ended = self._segment(s, i)
            parts.append((" " if blanks == 0 else "\n" * blanks) + seg)
            blanks = 0
            i += 1
        if ended:
            k = i
            while k < self.n:
                line = self.lines[k]
                s = line.strip(" \t")
                if s == "" or s.startswith("#"):
                    k += 1
                    continue
                if _indent(line) > ind:
                    raise YamlError("text after a comment that ended the value", k)
                break
        return _resolve("".join(parts)), i

    def _quoted(self, j, col):
        q = self.lines[j][col]
        i, p = j, col + 1
        out = []
        while True:
            line = self.lines[i]
            escaped_break = False
            while p < len(line):
                c = line[p]
                if q == "'" and c == "'":
                    if line[p + 1:p + 2] == "'":
                        out.append("'")
                        p += 2
                        continue
                    return self._after_quote("".join(out), i, p + 1)
                if q == '"' and c == '"':
                    return self._after_quote("".join(out), i, p + 1)
                if q == '"' and c == "\\":
                    if p + 1 == len(line):
                        escaped_break = True
                        p += 1
                        break
                    e = line[p + 1]
                    if e in _ESCAPES:
                        out.append(_ESCAPES[e])
                        p += 2
                        continue
                    if e in _HEX_LEN:
                        h = line[p + 2:p + 2 + _HEX_LEN[e]]
                        if len(h) != _HEX_LEN[e] or not re.match(r"^[0-9a-fA-F]+$", h):
                            raise YamlError("a bad escape in a double-quoted value", i, "quote")
                        out.append(chr(int(h, 16)))
                        p += 2 + len(h)
                        continue
                    raise YamlError("an unknown escape in a double-quoted value", i, "quote")
                out.append(c)
                p += 1
            if not escaped_break:
                while out and out[-1] in (" ", "\t"):
                    out.pop()
            i += 1
            blanks = 0
            while i < self.n and self.lines[i].strip(" \t") == "":
                blanks += 1
                i += 1
            if i >= self.n:
                raise YamlError("a quoted value is not closed", j, "quote")
            nxt = self.lines[i]
            p = len(nxt) - len(nxt.lstrip(" \t"))
            if escaped_break:
                out.append("\n" * blanks)
            else:
                out.append(" " if blanks == 0 else "\n" * blanks)

    def _after_quote(self, value, i, p):
        rest = self.lines[i][p:].lstrip(" ")
        if rest == "" or rest.startswith("#"):
            return value, i + 1
        raise YamlError("text after the closing quote; put the whole value inside the quotes",
                        i, "quote")

    def _block(self, j, ind, text):
        m = re.match(r"^([|>])([1-9]?)([+-]?)([1-9]?)[ ]*(#.*)?$", text.rstrip(" "))
        if not m or (m.group(2) and m.group(4)):
            raise YamlError("a bad '|' or '>' line", j)
        style, chomp = m.group(1), m.group(3)
        digit = m.group(2) or m.group(4)
        lowest = max(ind + 1, 1)
        i = j + 1
        if digit:
            width = lowest + int(digit) - 1
        else:
            width = lowest
            k = i
            while k < self.n:
                if self.lines[k].strip(" ") != "":
                    width = max(_indent(self.lines[k]), lowest)
                    break
                k += 1
        lines = []
        while i < self.n:
            line = self.lines[i]
            if line.strip(" ") == "":
                lines.append("")
                i += 1
                continue
            if _indent(line) < width:
                break
            lines.append(line[width:])
            i += 1
        trail = 0
        while lines and lines[-1] == "":
            lines.pop()
            trail += 1
        value = "\n".join(lines) if style == "|" else _fold(lines)
        if lines:
            if chomp == "+":
                value += "\n" * (trail + 1)
            elif chomp != "-":
                value += "\n"
        elif chomp == "+":
            value = "\n" * trail
        return value, i

    def _flow(self, j, col):
        depth = 0
        out = []
        i, p = j, col
        quote = None
        while i < self.n:
            line = self.lines[i]
            while p < len(line):
                c = line[p]
                if quote:
                    out.append(c)
                    if quote == '"' and c == "\\" and p + 1 < len(line):
                        out.append(line[p + 1])
                        p += 2
                        continue
                    if c == quote:
                        if quote == "'" and line[p + 1:p + 2] == "'":
                            out.append("'")
                            p += 2
                            continue
                        quote = None
                    p += 1
                    continue
                if c in ("'", '"'):
                    quote = c
                elif c == "#" and (p == 0 or line[p - 1] in " \t"):
                    break
                elif c in "[{":
                    depth += 1
                elif c in "]}":
                    depth -= 1
                    if depth == 0:
                        out.append(c)
                        f = _Flow("".join(out), j)
                        value = f.node()
                        if f.s[f.p:].strip():
                            raise YamlError("text inside the brackets that is not a value", j, "flow")
                        rest = line[p + 1:].lstrip(" ")
                        if rest and not rest.startswith("#"):
                            raise YamlError("text after the closing bracket", i, "flow")
                        return value, i + 1
                out.append(c)
                p += 1
            out.append(" ")
            i += 1
            p = 0
        raise YamlError("a bracket is not closed", j, "flow")


def builtin_load(text):
    try:
        return _Reader(text).load()
    except YamlError as exc:
        exc.line = _file_line(text, exc.line)
        raise


def get_loader(force_builtin=False):
    """Return (name, load) where load(text) returns data or raises YamlError."""
    if not force_builtin:
        try:
            import yaml  # optional
        except ImportError:
            yaml = None
        if yaml is not None:
            def load(text):
                try:
                    return yaml.safe_load(text)
                except yaml.YAMLError as exc:
                    mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
                    problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
                    raise YamlError(problem, _file_line(text, mark.line if mark is not None else None))
            return "PyYAML %s" % getattr(yaml, "__version__", "?"), load
    return "built-in reader", builtin_load


# ---------------------------------------------------------------- raw value scan

def _top_keys(lines):
    """Map each top-level key of the frontmatter to (first line, last line, text after the colon)."""
    base = None
    found = []
    for i, line in enumerate(lines):
        s = line.strip(" \t")
        if not s or s.startswith("#"):
            continue
        k = _indent(line)
        if base is None:
            base = k
        if k != base:
            continue
        m = re.match(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)[ ]*:(?=[ \t]|$)(.*)$", line[k:])
        if m:
            found.append([m.group(1), i, m.group(2)])
    spans = {}
    for n, (key, start, rest) in enumerate(found):
        end = found[n + 1][1] - 1 if n + 1 < len(found) else len(lines) - 1
        spans[key] = (start, end, rest)
    return spans, base or 0


def plain_comment(lines, key):
    """For an unquoted top-level value, find a ' #' that YAML reads as a comment.
    Returns (line index, text after the '#') or None."""
    spans, base = _top_keys(lines)
    if key not in spans:
        return None
    start, end, rest = spans[key]
    first = rest.lstrip(" ")
    rows = []
    if first and not first.startswith("#"):
        if first[:1] in ("'", '"', "|", ">", "[", "{", "&", "!", "*"):
            return None
        rows.append((start, first, True))
    for i in range(start + 1, end + 1):
        line = lines[i]
        s = line.strip(" \t")
        if not s:
            continue
        if _indent(line) <= base:
            break
        if not rows:
            if s[:1] in ("'", '"', "|", ">", "[", "{", "-", "&", "!", "*"):
                return None
            if s.startswith("#"):
                continue
        rows.append((i, s, False))
    for i, text, on_key_line in rows:
        if text.startswith("#") and not on_key_line:
            return i, text[1:]
        p = text.find(" #")
        if p >= 0:
            return i, text[p + 2:]
    return None


# ---------------------------------------------------------------- checks

class Report(object):
    def __init__(self, folder):
        self.folder = folder
        self.findings = []
        self.info = {}

    def add(self, level, code, message, line=None, file="SKILL.md"):
        self.findings.append({"level": level, "code": code, "file": file, "line": line,
                              "message": message})

    def error(self, code, message, line=None, file="SKILL.md"):
        self.add("error", code, message, line, file)

    def warning(self, code, message, line=None, file="SKILL.md"):
        self.add("warning", code, message, line, file)

    def count(self, level):
        return sum(1 for f in self.findings if f["level"] == level)


def _in_plugin(folder):
    cur = os.path.abspath(folder)
    for _ in range(7):
        if os.path.isfile(os.path.join(cur, ".claude-plugin", "plugin.json")):
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return False


def _exact_case_exists(root, rel):
    """True, False, or 'case' when the path exists only with other letter case."""
    full = os.path.join(root, rel)
    if not os.path.exists(full):
        return False
    cur = root
    for part in re.split(r"[\\/]+", rel):
        if part in ("", "."):
            continue
        if part == "..":
            cur = os.path.dirname(cur)
            continue
        try:
            entries = os.listdir(cur)
        except OSError:
            return True
        if part not in entries:
            return "case"
        cur = os.path.join(cur, part)
    return True


def _outside_code(lines, offset):
    """Yield (file line number, line) for body lines outside fenced code blocks."""
    fence = None
    for n, line in enumerate(lines):
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is None:
            if m:
                fence = m.group(1)
                continue
            yield offset + n, line
        elif m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) \
                and not line.strip()[len(m.group(1)):].strip():
            fence = None


def _tool_entries(value):
    items = value if isinstance(value, list) else [value]
    out = []
    for item in items:
        if item is None:
            continue
        cur, depth = "", 0
        for c in str(item):
            if c == "(":
                depth += 1
            elif c == ")":
                depth = max(0, depth - 1)
            if depth == 0 and c in ", \t\n":
                if cur.strip():
                    out.append(cur.strip())
                cur = ""
            else:
                cur += c
        if cur.strip():
            out.append(cur.strip())
    return out


def _key_line(spans, key, start):
    return start + spans[key][0] if key in spans else None


def _broad_program(spec):
    """The program a shell rule allows with any arguments, such as python3 in 'python3 *'."""
    m = re.match(r"^(\S+?)(?:\.exe)?(?:\s+(?:-c|-Command|-command|/c|/C|-e|--eval|-m))?\s*:?\s*\*$", spec)
    if m and m.group(1).lower() in BROAD_PROGRAMS:
        return m.group(1)
    return None


def check_tools(rep, value, line, body_text, base):
    if value is None:
        return
    if not isinstance(value, (str, list)):
        rep.warning("tools-format", "allowed-tools should be text or a list", line)
        return
    shell, edit, read, programs, rooted = [], [], [], [], []
    for entry in _tool_entries(value):
        m = re.match(r"^([A-Za-z_][\w-]*)(?:\((.*)\))?$", entry)
        if not m:
            continue
        tool, spec = m.group(1), m.group(2)
        spec = (spec or "").strip()
        open_ended = spec == "" or re.match(r"^[\s*:]*$", spec) is not None
        if tool in SHELL_TOOLS and open_ended:
            shell.append(tool)
        elif tool in EDIT_TOOLS and (open_ended or spec in UNSCOPED_PATHS):
            edit.append(tool)
        elif tool in READ_TOOLS and (open_ended or spec in UNSCOPED_PATHS):
            read.append(tool)
        if tool not in SHELL_TOOLS or open_ended:
            continue
        program = _broad_program(spec)
        if program:
            programs.append(entry)
        # A rule that ends with ':*' gets no finding of its own: the permissions page of the docs says that
        # Bash(ls:*) matches the same commands as Bash(ls *) (read on 2026-12-02).
        if re.search(r"\.claude[\\/]+skills[\\/]+" + re.escape(base) + r"[\\/]", spec):
            rooted.append(entry)
        if "${CLAUDE_" in spec and tool != "Bash":
            rep.warning("tools-var", "%s holds a ${CLAUDE_...} variable, which Claude Code replaces only in Bash "
                        "rules, so this rule keeps the text as written." % entry, line)
        elif "${CLAUDE_SKILL_DIR}" in spec:
            prefix = re.sub(r"\s*:?\s*\*\s*$", "", spec).strip()
            if prefix and prefix not in body_text:
                rep.warning("tools-unmatched", "%s matches no command the body writes. Write the rule and the "
                            "command as the same string, quotes included, or the command asks as usual."
                            % entry, line)

    def names(tools):
        return tools[0] if len(tools) == 1 else ", ".join(tools[:-1]) + " and " + tools[-1]

    if rooted:
        rep.warning("skill-path", "%s name%s the skill's own files by a path from the project root, which breaks "
                    "when the skill is installed elsewhere. Write the path from ${CLAUDE_SKILL_DIR}."
                    % (names(rooted), "s" if len(rooted) == 1 else ""), line)
    if shell:
        rep.warning("tools-broad", "allowed-tools pre-approves %s for every command: in the turn in which "
                    "the skill is invoked, Claude can run any command without a prompt. Remove it, or allow "
                    "only the exact command the skill runs." % names(shell), line)
    if programs:
        rep.warning("tools-broad", "allowed-tools pre-approves %s. A rule that allows a program with any "
                    "arguments grants nearly as much as a bare Bash, so allow only the exact command the skill "
                    "runs." % names(programs), line)
    if edit:
        rep.warning("tools-broad", "allowed-tools pre-approves %s with no path: in the turn in which the "
                    "skill is invoked, Claude can change any file without a prompt. Remove it, so edits ask as "
                    "usual." % names(edit), line)
    if read:
        rep.warning("tools-unscoped", "allowed-tools pre-approves %s for every path in the turn in which "
                    "the skill is invoked. Remove it, or scope it to the paths the skill reads." % names(read),
                    line)


def check_skill(folder, loader_name, load):
    rep = Report(folder)
    base = os.path.basename(os.path.abspath(folder))
    entries = os.listdir(folder)
    if "SKILL.md" in entries:
        fname = "SKILL.md"
    else:
        odd = [e for e in entries if e.lower() == "skill.md"]
        if not odd:
            rep.error("no-skill-md", "this folder has no SKILL.md", file="")
            return rep
        fname = odd[0]
        rep.error("wrong-case-file", "the file is named %s: a skill's file is SKILL.md, and on a "
                  "case-sensitive file system %s is a different name. Rename it." % (fname, fname),
                  file=fname)
    if base.lower() == "synced":
        rep.error("folder-reserved", "Claude Code keeps the folder name 'synced' for skills from "
                  "claude.ai and skips a skill of yours with that name. Rename the folder.", file="")
    if base.lower() == "anthropic-skills" or base.lower().startswith("anthropic-skills:"):
        if not _in_plugin(folder):
            rep.error("name-anthropic-skills", "outside a plugin, Claude Code loads no skill folder named "
                      "anthropic-skills: the name is kept for skills synced from claude.ai. Rename the folder.",
                      file="")
    path = os.path.join(folder, fname)
    if not os.path.isfile(path):
        rep.error("no-skill-md", "%s is a folder. Put the skill's text in a file named SKILL.md." % fname,
                  file=fname)
        return rep
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        rep.error("unreadable", "the file cannot be read: %s" % exc.strerror, file=fname)
        return rep
    text = None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        rep.warning("utf16", "the file is saved as UTF-16. The docs do not say how Claude Code reads that, "
                    "and most tools expect UTF-8, so save it as UTF-8 without a byte order mark.", 1, fname)
        try:
            text = raw.decode("utf-16")
        except UnicodeDecodeError:
            rep.error("not-utf8", "the file starts like UTF-16 but does not decode; save it as UTF-8",
                      file=fname)
            return rep
    elif raw[:3] == b"\xef\xbb\xbf":
        rep.warning("bom", "the file starts with a byte order mark. The docs say only that the opening --- "
                    "must be the first line and not how Claude Code treats the mark, so save the file as "
                    "UTF-8 without it to be safe.", 1, fname)
        raw = raw[3:]
    if text is None:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            n = raw[:exc.start].count(b"\n") + 1
            rep.error("not-utf8", "the file is not UTF-8 text: the byte at line %d is not valid UTF-8, and a "
                      "UTF-8 reader shows it as a replacement mark. Save the file as UTF-8." % n, n, fname)
            text = raw.decode("utf-8", "replace")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]

    data, fm_ok, body_start = {}, False, 0
    if not lines or lines[0].rstrip() != "---":
        first = next((l.strip() for l in lines if l.strip()), "")
        rep.error("no-frontmatter", "line 1 is not ---, so Claude Code reads no frontmatter and treats the "
                  "whole file as the content. The skill keeps only its folder name, and Claude sees the first "
                  "non-empty line of the file in place of a description. Put the --- block on line 1.",
                  1, fname)
        rep.info["listing_text"] = first
    else:
        close = next((n for n in range(1, len(lines)) if lines[n].rstrip() == "---"), None)
        if close is None:
            rep.error("unclosed-frontmatter", "the frontmatter has no closing --- line", 1, fname)
        else:
            block = lines[1:close]
            body_start = close + 1
            fm_text = "\n".join(block) + "\n"
            parsed = None
            bad = NON_PRINTABLE.search(fm_text)
            brk = YAML_BREAKS.search(fm_text)
            if brk:
                n = fm_text[:brk.start()].count("\n")
                rep.warning("yaml-break", "the frontmatter holds U+%04X, which YAML reads as a line break and "
                            "most editors do not show. Remove it." % ord(brk.group()), 2 + n, fname)
            if bad:
                n = fm_text[:bad.start()].count("\n")
                rep.error("yaml-char", "the frontmatter holds the control character U+%04X, which a YAML reader "
                          "refuses, so the frontmatter does not parse. Remove it." % ord(bad.group())
                          + YAML_TAIL, 2 + n, fname)
            else:
                try:
                    parsed = load(fm_text)
                except YamlUnsupported as exc:
                    rep.warning("yaml-unchecked", "the built-in reader cannot read this frontmatter (%s), so "
                                "the field checks were skipped. Simplify the YAML, or run the validator with "
                                "a Python that has PyYAML." % exc.message,
                                2 + exc.line if exc.line is not None else None, fname)
                except YamlError as exc:
                    yaml_error(rep, block, exc, fname)
                else:
                    if parsed is None:
                        parsed = {}
                    if not isinstance(parsed, dict):
                        rep.error("not-a-mapping", "the frontmatter is not 'key: value' lines", 2, fname)
                    else:
                        data, fm_ok = parsed, True
            check_duplicates(rep, block, fname)
            if fm_ok:
                check_fields(rep, data, block, fname, base, folder, "\n".join(lines[body_start:]))

    body = lines[body_start:]
    body_offset = body_start + 1
    check_body(rep, body, body_offset, fname, folder, text, base)
    check_secrets(rep, folder, body, body_offset, fname)
    check_python(rep, folder)
    return rep


def check_duplicates(rep, block, fname):
    seen = {}
    for i, line in enumerate(block):
        m = re.match(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)[ ]*:(?=[ \t]|$)", line)
        if not m:
            continue
        key = m.group(1)
        if key in seen:
            rep.error("duplicate-key", "the key '%s' appears twice (lines %d and %d). Some YAML readers refuse "
                      "the whole frontmatter for that, others keep only the last value. Keep one."
                      % (key, 2 + seen[key], 2 + i), 2 + i, fname)
        else:
            seen[key] = i


YAML_TAIL = (" When its YAML does not parse, Claude Code loads the skill with no fields: /name still runs it, "
             "but Claude cannot match its description. To see whether Claude Code itself reads it, run "
             "claude plugin validate on the skills folder.")


def yaml_error(rep, block, exc, fname):
    spans, _ = _top_keys(block)
    line = exc.line
    if line is not None and block:
        # A reader can point past the fault, at a blank line or the end; step back to the text.
        line = min(line, len(block) - 1)
        while line > 0 and not block[line].strip():
            line -= 1
    owner = None
    if line is not None:
        for key, (start, end, _rest) in spans.items():
            if start <= line <= end:
                owner = key
    text = block[line] if line is not None and 0 <= line < len(block) else ""
    where = 2 + line if line is not None else 2
    value = spans[owner][2].lstrip(" ") if owner else ""
    plain = owner and value[:1] not in ("'", '"', "|", ">", "[", "{")
    on_key_line = owner and line == spans[owner][0]
    if on_key_line:
        text = spans[owner][2]
    if owner in ("description", "when_to_use") and plain and (": " in text or text.rstrip().endswith(":")):
        rep.error("description-colon", "%s is an unquoted value with ': ' in it, which a strict YAML reader "
                  "takes as a new key, so the frontmatter does not parse here. Put the whole value in double "
                  "quotes." % owner + YAML_TAIL, where, fname)
        return
    hint = ""
    message = exc.message or ""
    if "\t" in text:
        hint = " The line holds a tab; use spaces, or quote the value."
    elif "escape" in message:
        hint = (" Inside double quotes a backslash starts an escape: write \\\\ for a backslash, or put the "
                "value in single quotes.")
    elif owner and not on_key_line and text.strip() and _indent(text) == 0 and ":" not in text:
        hint = (" Line %d is not a 'key: value' line. If the frontmatter should end before it, add the closing "
                "--- line there." % where)
    elif owner and not plain:
        hint = " Check that %s's quotes or brackets open and close once." % owner
    elif owner and ": " in text:
        hint = " An unquoted value with ': ' in it reads as a new key; quote the value."
    rep.error("yaml-error", "the frontmatter is not valid YAML here (%s)." % message + hint + YAML_TAIL,
              where, fname)


def check_fields(rep, data, block, fname, base, folder, body_text):
    spans, _ = _top_keys(block)
    in_plugin = _in_plugin(folder)

    def at(key):
        return _key_line(spans, key, 2)

    for key in data:
        if not isinstance(key, str) or key in KNOWN_FIELDS:
            continue
        norm = key.lower().replace("_", "-")
        guess = [f for f in KNOWN_FIELDS if f.replace("_", "-") == norm]
        msg = "Claude Code ignores the unknown field '%s' without an error" % key
        if guess:
            msg += "; did you mean '%s'?" % guess[0]
        rep.warning("unknown-field", msg, at(key), fname)

    name = data.get("name")
    if "name" not in data or name is None:
        rep.warning("name-missing", "no name field: Claude Code uses the folder name, and the open "
                    "standard requires the field", None, fname)
        check_name(rep, base, None, fname, "the folder name")
        if not in_plugin:
            check_name_in_use(rep, base, None, fname, "the folder name")
    elif not isinstance(name, str):
        rep.error("name-invalid", "name is not text", at("name"), fname)
    else:
        rep.info["name_shown"] = name
        check_name(rep, name, at("name"), fname, "name", in_plugin)
        if not in_plugin:
            check_name_in_use(rep, name, at("name"), fname, "name")
            if name != base:
                check_name_in_use(rep, base, None, fname, "the folder name")
        if name != base and not in_plugin:
            rep.warning("name-folder-mismatch", "name is '%s' but the folder is '%s'. Claude Code loads it: the "
                        "name sets the command and the folder name also runs the skill. The open standard "
                        "requires the two to match, so rename one of them." % (name, base), at("name"), fname)

    desc = data.get("description")
    line = at("description")
    if "description" not in data or desc is None or (isinstance(desc, str) and not desc.strip()):
        rep.error("description-missing", "no description: Claude decides from it when to load the "
                  "skill, and without it Claude Code takes the first non-empty line of the content", line, fname)
    elif not isinstance(desc, str):
        rep.error("description-not-text", "description is not text (YAML reads it as %s); put it in "
                  "double quotes" % type(desc).__name__, line, fname)
    else:
        rep.info["description"] = desc
        cut = plain_comment(block, "description")
        if cut is not None:
            row, after = cut
            shown = desc if len(desc) <= 60 else "..." + desc[-60:]
            rep.error("description-cut", "description is an unquoted value, and YAML ends such a value where "
                      "' #' starts a comment, so the description ends at \"%s\". Put the whole value in double "
                      "quotes, or move a comment to its own line." % shown, 2 + row, fname)
        broad = BROAD_RE.search(desc)
        if broad:
            rep.warning("description-broad", "the description ties the skill to something that happens in "
                        "almost every task (\"%s\"), so Claude may load it on unrelated work. Name the job and "
                        "the requests it is for instead." % broad.group(0), line, fname)
        if len(desc) > 1024:
            rep.error("description-too-long", "description has %d characters; the open standard and "
                      "claude.ai uploads allow 1,024" % len(desc), line, fname)
        if "<" in desc or ">" in desc:
            rep.warning("description-angle-brackets", "description holds < or >, which Claude Code shows as &lt; "
                        "and &gt;, and the platform docs allow no XML tags in a description. Write [file] "
                        "instead of <file>.", line, fname)
        extra = data.get("when_to_use")
        if not WHEN_RE.search(desc) and not (isinstance(extra, str) and extra.strip()):
            rep.warning("description-no-when", "the description does not say when to use the skill; add "
                        "the requests or situations it is for", line, fname)
        if isinstance(extra, str) and len(desc) + len(extra) > 1536:
            rep.warning("listing-cut", "description and when_to_use together have %d characters; the "
                        "skill listing cuts them at 1,536" % (len(desc) + len(extra)), line, fname)

    extra = data.get("when_to_use")
    extra_cut = plain_comment(block, "when_to_use") if isinstance(extra, str) else None
    if extra_cut is not None:
        rep.error("description-cut", "when_to_use is an unquoted value, and YAML ends such a value where ' #' "
                  "starts a comment, so the text is cut there. Put the whole value in double quotes.",
                  2 + extra_cut[0], fname)
    if isinstance(extra, str) and BROAD_RE.search(extra):
        rep.warning("description-broad", "when_to_use ties the skill to something that happens in almost every "
                    "task (\"%s\"), so Claude may load it on unrelated work." % BROAD_RE.search(extra).group(0),
                    at("when_to_use"), fname)

    check_tools(rep, data.get("allowed-tools"), at("allowed-tools"), body_text, base)

    dmi = data.get("disable-model-invocation")
    if dmi is True or (isinstance(dmi, (str, int)) and str(dmi).strip().lower() in ("true", "yes", "on", "1")):
        rep.info["invocation"] = ("disable-model-invocation is on: Claude never starts this skill by itself and "
                                  "its description is not in Claude's context, so only /%s runs it"
                                  % (name if isinstance(name, str) and name else base))

    comp = data.get("compatibility")
    if isinstance(comp, str) and len(comp) > 500:
        rep.error("compatibility-too-long", "compatibility has %d characters; the limit is 500" % len(comp),
                  at("compatibility"), fname)
    if "metadata" in data and data["metadata"] is not None and not isinstance(data["metadata"], dict):
        rep.warning("metadata-not-map", "metadata is not a map, so Claude Code drops it",
                    at("metadata"), fname)


def check_name(rep, name, line, fname, what, in_plugin=False):
    problems = []
    if len(name) > 64:
        problems.append("has %d characters (the limit is 64)" % len(name))
    if not NAME_RE.match(name):
        if re.search(r"[A-Z]", name):
            problems.append("has capital letters")
        if re.search(r"[^A-Za-z0-9-]", name):
            problems.append("has characters other than lowercase letters, digits and hyphens")
        if "--" in name:
            problems.append("has two hyphens in a row")
        if name.startswith("-") or name.endswith("-"):
            problems.append("starts or ends with a hyphen")
        if not problems:
            problems.append("breaks the name rules")
    if problems:
        rep.error("name-invalid", "%s '%s' %s; use lowercase letters, digits and single hyphens"
                  % (what, name, " and ".join(problems)), line, fname)
    low = name.lower()
    if low == "anthropic-skills" or low.startswith("anthropic-skills:"):
        if in_plugin or what == "the folder name":
            return  # loads inside a plugin; the folder case is reported once, by check_skill

        rep.error("name-anthropic-skills", "outside a plugin, Claude Code loads no skill named anthropic-skills: "
                  "the name is kept for skills synced from claude.ai. Pick another name.", line, fname)
        return
    words = re.split(r"[^a-z0-9]+", low)
    for word in RESERVED_WORDS:
        if word in words:
            rep.warning("name-reserved", "%s '%s' holds the word '%s'. Claude Code loads it, but claude.ai uploads "
                        "and the Skills API refuse a name with 'anthropic' or 'claude' in it. Rename it only if "
                        "the skill must go there." % (what, name, word), line, fname)


NAME_IN_USE_TAIL = (" The validator's list of names is from the commands page and the skills page of the Claude "
                    "Code docs as of 2026-12-02.")


def check_name_in_use(rep, name, line, fname, what):
    """Warn when the command name is one that Claude Code uses. The whole name is compared, never a
    part of it, so my-run and verify-invoices get no warning."""
    group = next((g for g in ("not-loaded", "commit", "bundled", "built-in") if name in CLAUDE_CODE_NAMES[g]),
                 None)
    if group is None:
        return
    if group == "not-loaded":
        effect = ("Where `/ship` is available, Claude Code does not load a skill or command of yours named `ship`, "
                  "`ship-local` or `steward`, and the bundled `/ship` or `/steward` runs instead. Choose another "
                  "name.")
    elif group == "commit":
        effect = ("In Claude Code 2.1.286 or later, the built-in commit instructions tell Claude to run a skill "
                  "named `verify` or `simplify` right before each commit, except for changes to docs or tests. "
                  "Three things must be true when the session starts: the skill loads from the enterprise, "
                  "personal or project location, Claude can invoke it, and the `includeGitInstructions` setting "
                  "is not turned off. From those locations the skill also replaces the bundled `/%s`, unless "
                  "Claude Code reserves the name. Choose another name unless the user wants these effects." % name)
    elif group == "bundled":
        effect = ("It is the name of a bundled skill. From the enterprise, personal or project location, a skill "
                  "of yours with that name replaces the bundled `/%s`, unless Claude Code reserves the name, and "
                  "an alias of the bundled skill still runs the bundled skill. Choose another name unless the "
                  "user wants the effect." % name)
    else:
        effect = ("It is the name of a built-in command. In a local terminal session, a skill of yours with that "
                  "name in the enterprise, personal or project location replaces the built-in `/%s`, but not its "
                  "aliases, which still run the built-in command. Choose another name unless the user wants the "
                  "effect." % name)
    rep.warning("name-in-use", "%s '%s' is a name that Claude Code uses. %s%s"
                % (what, name, effect, NAME_IN_USE_TAIL), line, fname)


def check_body(rep, body, offset, fname, folder, text, base):
    words = sum(len(l.split()) for l in body)
    rep.info["body_lines"] = len(body)
    rep.info["body_words"] = words
    if len(body) > 500:
        rep.warning("body-long", "the body has %d lines; the docs advise keeping SKILL.md under 500. Move "
                    "reference material to files it links." % len(body), None, fname)
    elif len(body) > 200:
        rep.warning("body-size", "the body has %d lines, and every line stays in context each time the skill "
                    "runs. A one-job skill rarely needs more than 150: move rare-case rules and long examples "
                    "to a references file, with a line that says when to read it." % len(body), None, fname)
    use = re.search(r"\$\{?CLAUDE_PLUGIN_(ROOT|DATA)\}?[\"']?[/\\]", text)
    if use and not _in_plugin(folder):
        n = text[:use.start()].count("\n") + 1
        rep.warning("plugin-root", "a path starts with ${CLAUDE_PLUGIN_ROOT} or ${CLAUDE_PLUGIN_DATA}, which "
                    "Claude Code replaces only in plugin skills, and no .claude-plugin/plugin.json was found above "
                    "this folder. In a project skill, or any other skill outside a plugin, the variable is not "
                    "filled in and the path fails: use ${CLAUDE_SKILL_DIR} for files in the skill folder. In a "
                    "plugin with no manifest, the variable is filled in and the path works, since the manifest is "
                    "optional.", n, fname)
    m = re.search(r"\$CLAUDE_SKILL_DIR\b", text)
    if m:
        n = text[:m.start()].count("\n") + 1
        rep.warning("skill-dir-form", "write ${CLAUDE_SKILL_DIR} with braces, the form the docs list for "
                    "substitution", n, fname)
    m = re.search(r"\.claude[\\/]+skills[\\/]+" + re.escape(base) + r"[\\/]", "\n".join(body))
    if m:
        n = offset + "\n".join(body)[:m.start()].count("\n")
        rep.warning("skill-path", "the body names the skill's own files by a path from the project root, which "
                    "breaks when the skill is installed elsewhere or the working folder changes. Write the path "
                    "from ${CLAUDE_SKILL_DIR}.", n, fname)
    check_bundled(rep, text, fname, folder)
    joined = "\n".join(body)
    clean = re.sub(r"<!--.*?-->", lambda c: "\n" * c.group().count("\n"), joined, flags=re.S)
    for n, line in _outside_code(clean.split("\n") if body else [], offset):
        h = re.match(r"^ {0,3}#{1,6}\s+(.*)$", line)
        if h:
            title = h.group(1).rstrip().rstrip("#").rstrip()
            norm = re.sub(r"^(step|section|part)?\s*\d+(\.\d+)*[.):]?\s*", "", title.strip(), flags=re.I)
            norm = re.sub(r"[^a-z0-9 ]+", " ", norm.lower())
            norm = " ".join(norm.split())
            if norm in AUTHORING_HEADINGS:
                rep.warning("authoring-heading", "the section '%s' looks like authoring material. The body loads "
                            "only after the skill was picked, so such a section costs context on every use and "
                            "does not help triggering: put triggers and limits in the description. Keep it only "
                            "if Claude needs it while the skill runs." % title, n, fname)
        check_links(rep, line, n, fname, folder)


def check_bundled(rep, text, fname, folder):
    """Every ${CLAUDE_SKILL_DIR}/... path in SKILL.md must name a file or folder in the skill."""
    seen = set()
    for m in re.finditer(r"\$\{CLAUDE_SKILL_DIR\}[\\/]([^\s\"'`)\]>|;&,]+)", text):
        rel = m.group(1).rstrip(".:")
        if rel in seen or re.search(r"[*?<>${}\[]", rel):
            continue
        seen.add(rel)
        found = _exact_case_exists(folder, rel)
        n = text[:m.start()].count("\n") + 1
        if found is False:
            rep.error("missing-file", "${CLAUDE_SKILL_DIR}/%s names no file in the skill folder, so the command "
                      "fails when the skill runs. Add the file, or fix the path." % rel, n, fname)
        elif found == "case":
            rep.error("missing-file", "${CLAUDE_SKILL_DIR}/%s matches a file only with other letter case; it "
                      "breaks on case-sensitive file systems" % rel, n, fname)


def check_links(rep, line, n, fname, folder):
    from urllib.parse import unquote
    line = re.sub(r"(`+)(.+?)\1", "", line)
    if re.match(r"^ {0,3}\[\^[^\]]*\]:", line):
        return  # a footnote definition
    targets = []
    for m in re.finditer(r"\]\(", line):
        p = m.end()
        while p < len(line) and line[p] == " ":
            p += 1
        if line[p:p + 1] == "<":
            q = line.find(">", p)
            if q < 0 or line[q + 1:q + 2] not in ("", ")", " ", "\t"):
                continue  # not a link destination in angle brackets, such as (<name>.md)
            targets.append((line[p + 1:q], False))
            continue
        depth, q = 0, p
        while q < len(line):
            c = line[q]
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break
                depth -= 1
            elif c in " \t":
                break
            q += 1
        rest = line[q:].lstrip(" \t")
        spaced = line[q:q + 1] in (" ", "\t") and rest[:1] not in ('"', "'", "(", ")", "")
        if spaced:
            end = line.find(")", q)
            targets.append((line[p:end if end > 0 else len(line)], True))
        else:
            targets.append((line[p:q], False))
    d = re.match(r"^ {0,3}\[[^\]]+\]:\s*(\S+)", line)
    if d:
        targets.append((d.group(1).strip("<>"), False))
    for target, spaced in targets:
        t = target.split("#", 1)[0].split("?", 1)[0]
        if not t or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", t) or t.startswith(("/", "\\", "~")):
            continue
        if spaced:
            rep.warning("link-space", "the link target '%s' holds a space, so Markdown does not read it as a link. "
                        "Write it as <%s> or with %%20 for each space." % (target, target), n, fname)
            continue
        t = t.replace("${CLAUDE_SKILL_DIR}/", "")
        if "$" in t or "{" in t:
            continue
        t = unquote(t)
        if os.path.normpath(t).replace("\\", "/").startswith("../") or os.path.normpath(t) == "..":
            rep.warning("link-outside", "the link to %s leaves the skill folder, so it breaks when the skill is "
                        "installed somewhere else. Put the file in the skill folder." % target, n, fname)
            continue
        found = _exact_case_exists(folder, t)
        last = t.rstrip("/").split("/")[-1]
        if found is False and "/" not in t.rstrip("/") and "." not in last:
            rep.warning("link-placeholder", "the link to %s points to no file. If it is an example, put it in "
                        "backticks; if it is a file, add it." % target, n, fname)
        elif found is False:
            rep.error("dead-link", "the link to %s points to no file in the skill folder" % target, n, fname)
        elif found == "case":
            rep.error("dead-link", "the link to %s matches a file only with other letter case; it breaks "
                      "on case-sensitive file systems" % target, n, fname)


SAMPLE_DIRS = ("fixtures", "fixture", "testdata", "test-data", "templates", "assets", "examples", "samples")
TEST_DIRS = ("tests", "test")


def check_python(rep, folder):
    """Bundled Python must compile. Files under a fixtures, templates or assets folder are data and
    are skipped; a test file that does not compile is a warning."""
    skipped = 0
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            full = os.path.join(root, f)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            parts = [p.lower() for p in rel.split("/")[:-1]]
            if any(p in SAMPLE_DIRS for p in parts):
                skipped += 1
                continue
            level = rep.warning if any(p in TEST_DIRS for p in parts) else rep.error
            try:
                with open(full, "rb") as fh:
                    src = fh.read()
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    compile(src, rel, "exec", dont_inherit=True)
            except SyntaxError as exc:
                level("python-syntax", "does not compile under Python %d.%d: %s"
                      % (sys.version_info[0], sys.version_info[1], exc.msg), exc.lineno, rel)
            except (ValueError, OSError) as exc:
                level("python-syntax", "cannot be read as Python: %s" % exc, None, rel)
    if skipped:
        rep.info["python_skipped"] = skipped


# ---------------------------------------------------------------- secrets rule

# A skill that saves or sends content needs one line that keeps secrets out of it. This check reads
# the body of SKILL.md and the text files under references/. It finds the lines that save or send
# (CLAUDE.md, memory, notes, a report, a log, a commit, a README, a page, a web request) and the
# lines that keep a secret or a private value out. It warns when it finds the first kind and none of
# the second. The patterns read plain English, so they can miss a line either way: the result is a
# warning, never an error. A finding names the file and the line, and never quotes the line.

SECRET_TEXT_EXT = (".md", ".markdown", ".txt", ".text", ".rst", ".json", ".jsonl", ".yaml", ".yml", ".toml",
                   ".js", ".mjs", ".cjs", ".ts", ".html", ".htm", ".csv", ".xml", ".ini", ".cfg")
# What a secret or a private value is called. A bare "key" or "token" counts only next to the other
# one, since alone they also name YAML keys, design tokens and model tokens.
_SECRET_NOUN = (
    r"(?:(?<!\w)(?:secrets?|pass(?:words?|phrases?|wd)|credentials?"
    r"|(?:api|access|secret|private|ssh|signing|encryption|service|deploy)[ _-]?keys?"
    r"|(?:access|auth|api|bearer|session|refresh|oauth|github|personal[ -]access|login|csrf|jwt|id)[ _-]?tokens?"
    r"|cookies?|session[ _-]?ids?|connection[ -]strings?"
    r"|(?:private|personal|sensitive|confidential)[ -](?:values?|details?|data|info|information|paths?|names?"
    r"|e-?mails?|mailbox(?:es)?|address(?:es)?|numbers?|figures?|strings?)"
    r"|pii|machine[ -]paths?|(?:absolute |full )?home[ -](?:folder |directory |dir )?paths?"
    r"|(?<!\bthe )user ?names?|login names?|(?:e-?mail|mail)[ -]address(?:es)?"
    r"|(?:client|customer)(?:'s)?[ -](?:names?|data|files?|prices?|figures?|details?)"
    r"|cost reports?|ledgers?|bank (?:records?|statements?|details?)|tax (?:records?|returns?)"
    r"|revenue (?:figures?|numbers?))"
    r"|(?<![\w.])\.env)\b")
SECRET_NOUN_RE = re.compile(r"(?i)" + _SECRET_NOUN)
SECRET_PAIR_RE = re.compile(r"(?i)\bkeys?\b[^.;:]{0,40}?\btokens?\b|\btokens?\b[^.;:]{0,40}?\bkeys?\b")
_SECRET_LIST = r"(?:[\w.'-]+[ ,]+(?:or |and )?){0,4}?"
# Text up to the end of a sentence; a dot inside a name such as .env or notes.md does not end it.
_SPAN = r"(?:[^.;]|\.(?=\w))"
_SPAN_NC = r"(?:[^.;:]|\.(?=\w))"
_SECRET_DOES = (
    r"(?:writ(?:e|es|ing|ten)|wrote|sav(?:e|es|ed|ing)|stor(?:e|es|ed|ing)|puts?|putting|includ(?:e|es|ed|ing)"
    r"|adds?|added|print(?:s|ed|ing)?|logs?|logged|echo(?:es|ed)?|show(?:s|n|ed)?|display(?:s|ed)?|quot(?:e|es|ed|ing)"
    r"|cop(?:y|ies|ied)|past(?:e|es|ed)|commit(?:s|ted)?|push(?:es|ed)?|send(?:s)?|sent|upload(?:s|ed)?"
    r"|post(?:s|ed)?|shar(?:e|es|ed)|publish(?:es|ed)?|record(?:s|ed)?|hard-?cod(?:e|es|ed)|embed(?:s|ded)?"
    r"|expos(?:e|es|ed)|reveal(?:s|ed)?|leak(?:s|ed)?|go|goes|gets?|enter(?:s)?|appear(?:s)?|ends? up"
    r"|travel(?:s)?|reach(?:es)?|open(?:s|ed)?|read(?:s)?|ask(?:s)?\s+for|belongs?|carr(?:y|ies)"
    r"|spell(?:s)?\s+out|name(?:s|d)?|tak(?:e|es|en)|us(?:e|es|ed)|contain(?:s|ing)?|lets?|leav(?:e|es))")
_SECRET_INTO = (r"(?:(?:go|goes|gets?|enters?|appears?|ends? up|belongs?|travels?|reach(?:es)?|stays?|is|are|may"
                r"|can|will|should|must)\s+(?:[\w-]+\s+){0,2}?(?:in|into|on|onto|to|inside|through)"
                r"|(?:is|are|gets?) (?:shown|printed|logged|written|stored|saved|quoted|kept|sent|committed|published"
                r"|copied|pasted|echoed))")
# The shapes of a rule that keeps a value out, each with a secret noun in the same sentence.
SECRET_RULE_SHAPES = (
    re.compile(r"(?i)\b(?:redact\w*|mask(?:s|ed|ing)?|strip(?:s|ped|ping)?|scrub\w*|censor\w*|withh[eo]ld\w*"
               r"|saniti[sz]\w*|anonymi[sz]\w*|obfuscat\w*|hid(?:e|es|ing)|omit(?:s|ted|ting)?|off[ -]limits?"
               r"|exclud(?:e|es|ed|ing))\b"
               r"|\b(?:keep|keeps|kept|keeping|leave|leaves|left|leaving|stay|stays|stayed|staying)\b" + _SPAN
               + r"{0,60}?\bout\b"
               r"|\bhold(?:s|ing)?\s+(?:[\w-]+\s+){0,3}back\b|\bheld\s+back\b"
               r"|\breplac(?:e|es|ed|ing)\b" + _SPAN + r"{0,140}?\b(?:with|by)\s+(?:(?:a|an|its|their)\s+)?"
               r"(?:placeholders?|tags?|markers?|masks?|stars|shapes?|names?|kinds?|variables?|YOUR_|REDACTED|[\[<*])"
               r"|\bin place of\b|\b(?:a|an|with|by|as|use|uses|using|writes?|writing)\s+(?:\w+\s+)?placeholders?\b"
               r"|\[(?:secret|redacted|value withheld|removed)[^\]]*\]|<redacted|\bredacted\b"
               r"|\bby (?:its|their) (?:names?|kinds?|shapes?|types?)\b"
               r"|\b(?:never|not) (?:by )?(?:the|its|their) (?:values?|text|contents?)\b"
               r"|\bask(?:s|ing)?\s+(?:(?:the user|first|once)\s+)?before\b"
               r"|\bremov(?:e|es|ed|ing)\b" + _SPAN + r"{0,80}?\bfrom\b"
               r"|\bremov(?:e|es|ed|ing)\s+(?:(?:any|every|each|all|the)\s+)?" + _SECRET_NOUN),
    re.compile(r"(?i)\b(?:never|nothing|nor|cannot|not|under no circumstances|avoid(?:s|ing)?|\w+n['\u2019]t)\s+(?!(?:forget|forgets|forgot|hesitate|fail|fails|skip|skips|neglect|miss)\b)(?:[\w-]+\s+){0,2}?"
               + _SECRET_DOES + r"\b"),
    re.compile(r"(?i)\bno\s+" + _SECRET_LIST + _SECRET_NOUN + _SPAN_NC + r"{0,60}?\b" + _SECRET_INTO + r"\b"),
    re.compile(r"(?i)\b(?:contains?|holds?|has|have|carr(?:y|ies)|shows?|prints?|includes?|names?|quotes?|lists?|logs?"
               r"|keeps?|writes?|stores?|saves?|puts?|sends?|takes?|asks? for|reads?|opens?|cop(?:y|ies)|pastes?"
               r"|echo(?:es)?|records?)\s+no\s+" + _SECRET_LIST + _SECRET_NOUN
               + r"|\bfree (?:of|from)\s+(?:any\s+)?" + _SECRET_NOUN),
    re.compile(r"(?i)\bno\s+" + _SECRET_LIST + _SECRET_NOUN + _SPAN_NC + r"{0,20}?\b(?:in|into|on|inside)\s+"
               r"(?:(?:a|an|the|any|its|this|every|each|one)\s+)?[\w`.<>/-]+"),
    re.compile(r"(?i)\b(?:is|are|must be|should be)\s+never\s+(?:an?\s+|the\s+)?(?:[\w-]+\s+)?" + _SECRET_NOUN),
    re.compile(r"(?i),\s*(?:not|never)\s+(?:(?:the|a|an|its|their|your|any)\s+)?"
               r"(?:(?!(?:in|into|on|at|to|from|with|by|for|as|of)\b)[\w-]+\s+)?" + _SECRET_NOUN),
    re.compile(r"(?i)" + _SECRET_NOUN + _SPAN_NC + r"{0,80}?\b(?:(?:never|not|only)\s+(?:in|into|inside|on)\b"
               r"|in\s+\S+\s+only\b)"),
)
# Two shapes that need no secret noun: naming the variable and not the value, and a leak scan gate.
SECRET_RULE_BARE = re.compile(
    r"(?i)\bnam(?:e|es|ed|ing)\b" + _SPAN + r"{0,60}?\b(?:variables?|settings?|place|store|vault|file)\b" + _SPAN
    + r"{0,50}?\b(?:never|not|instead of)\b" + _SPAN + r"{0,20}?\bvalues?\b"
    r"|\b(?:variables?|settings?)\s+names?\b" + _SPAN + r"{0,50}?\b(?:never|not|instead of)\b" + _SPAN
    + r"{0,20}?\bvalues?\b"
    r"|\bleak[ -]?scan\w*\b" + _SPAN + r"{0,80}?\b(?:stop|stops|abort|aborts|refuse|refuses|block|blocks|fail"
    r"|fails)\b"
    r"|\b(?:stop|stops|abort|aborts|refuse|refuses|block|blocks)\b" + _SPAN + r"{0,60}?\bleak")
# A sentence that says a secret is not needed is no rule: "No API key is needed."
SECRET_NOT_NEEDED_RE = re.compile(
    r"(?i)\b(?:no|without)\s+(?:[\w-]+[ ,]+){0,4}?(?:is |are )?(?:needed|required|necessary)\b"
    r"|\b(?:needs?|requires?|required|needed)\s+no\b[^.;]*"
    r"|\b(?:does|do)(?:n't| not)\s+(?:need|require)\b[^.;]*|\bnot (?:needed|required|necessary)\b"
    r"|\bthere(?:'s| is| are| was| were) no\b[^.;,]*"
    r"|\b(?:if|when|unless|until|whether)\b[^.;,]{0,80}?(?:\b(?:no|not)\b|n't\b)[^.;,]*")

SAVE_VERB_RE = re.compile(
    r"(?i)(?<![\w/-])(?:writ(?:e|es|ing|ten)|wrote|sav(?:e|es|ed|ing)|stor(?:e|es|ed)|append(?:s|ed|ing)?"
    r"|record(?:s|ed)?|commit(?:s|ted|ting)?|push(?:es|ed)?|publish(?:es|ed|ing)?|post(?:s|ed)?"
    r"|send(?:s|ing)?|sent|upload(?:s|ed|ing)?|fold(?:s|ed)?|adds?|added|puts?|install(?:s|ed)?|mov(?:e|es|ed)|submit(?:s|ted)?"
    r"|log(?:s|ged)?(?!\s+(?:in|into|out|on)\b)|creat(?:e|es|ed)|generat(?:e|es|ed)|updat(?:e|es|ed)"
    r"|export(?:s|ed)?|produc(?:e|es|ed)|cop(?:y|ies|ied)(?=\s+(?:[`\"']|[\w./<>{}*#-]{1,200}\.\w|[^.;]{0,80}\b(?:into|to)\s)))(?![\w-])")
SAVE_WINDOW = 120
# Where saved content goes, in the order the check names them.
SECRET_SINKS = (
    ("loaded", re.compile(r"(?i)\bCLAUDE(?:\.local)?\.md\b|\bAGENTS\.md\b"
                          r"|\.claude[\\/](?:rules|skills|agents|commands)\b|\bMEMORY\.md\b|\blab[ -]notes?\b"
                          r"|\bLABS\.md\b|\binstruction files?\b|\brules? files?\b|\bSKILL\.md\b")),
    ("memory", re.compile(r"(?i)\bmemory_store\b|\b(?:a|the|session|one|its|auto|new) memor(?:y|ies)\b"
                          r"|\bmemory (?:notes?|files?|tool|store|entry|entries)\b|\b(?:in|into|to) memory\b")),
    ("commit", re.compile(r"(?i)\bcommit messages?\b|\b(?:a|the|one) (?:local |new |release )?commit\b")),
    ("readme", re.compile(r"\bREADME(?:\.md)?\b")),
    ("notes", re.compile(r"(?i)\b(?:a|the|its|session|release|desk|one|each|your) notes?\b|\bnotes (?:file|folder)\b")),
    ("report", re.compile(r"(?i)\b(?:a|the|its|this|each|every|one|your)\s+(?:[\w-]+\s+)?(?:reports?|summar(?:y|ies))\b"
                          r"|\bREPORT\.md\b|\bsummary\.md\b")),
    ("log", re.compile(r"(?i)\b(?:a|the|its|run|audit|work|change)[ -]?logs?\b|\.log\b|\bworklog\b|\bchangelog\b")),
    ("transcript", re.compile(r"(?i)\btranscripts?\b")),
    ("roadmap", re.compile(r"(?i)\broadmaps?\b(?!\s+(?:calls?|meetings?|sessions?|conversations?)\b)")),
    ("page", re.compile(r"(?i)\b(?:a|an|the|each|every|its|this|one|new|web)\s+(?:[\w-]+\s+)?pages?\b|\.html?\b"
                        r"|\bslides?\b|\bdecks?\b|\b(?:a|the|social|blog) posts?\b")),
    ("message", re.compile(r"(?i)\b(?:e-?mail|Slack|Discord) (?:message|post|reply)\b|\bclient repl(?:y|ies)\b"
                           r"|\brepl(?:y|ies) to (?:the|a) client\b")),
    ("record", re.compile(r"(?i)\b(?:the|a|its|this) (?:record|records|catalog|inventory|lessons?|case files?)\b"
                          r"|\bcatalog entr(?:y|ies)\b")),
    ("service", re.compile(r"(?i)\bto (?:OpenAI|GitHub|an? (?:outside|external|third[- ]party|remote) "
                           r"(?:service|API|server|host))\b|\bto https?://|\bto (?:the |an? |its |each )?"
                           r"(?:[\w'-]+\s+){0,2}?(?:endpoints?|webhooks?|URLs?|servers?|APIs?|dashboards?|hosts?"
                           r"|channels?|buckets?)\b")),
    ("file", re.compile(r"(?i)(?<![\w*{}<>/\\#-])[\w*{}<>/\\#-]{1,200}\.(?:md|txt|log|jsonl|srt|vtt)\b")),
)
# Words that save or send by themselves.
SECRET_SINK_WORDS = (
    ("commit", re.compile(r"(?i)\bgit commit\b|\bgit push\b"
                          r"|\bcommit(?:s|ted)? (?:it|them|the|this|that|these|those|each|every|all|its)\b"
                          r"|\bpush(?:es|ed)? (?:it |them |the (?:branch|commits?|tags?|clone|changes"
                          r"|repo(?:sitory)?) )?to (?:origin|the remote|GitHub|main)\b"
                          r"|\bpush(?:es|ed)? the (?:branch|commits?|tags?|clone|repo(?:sitory)?)\b")),
    ("memory", re.compile(r"(?i)\bmemory_store\b")),
    ("request", re.compile(r"(?i)\bWeb(?:Fetch|Search)\b|\bcurl\b|\bwget\b"
                           r"|\b(?:https?|web|API|POST) (?:request|call)s?\b|\bwebhooks?\b|\brequests\.(?:post|put)\b"
                           r"|\burlopen\b|\bfetch\(|\bgh (?:pr|issue|release|api|gist)\b")),
)
SECRET_PASSIVE_RE = re.compile(
    r"(?i)\s+(?:(?:is|are|was|were|gets?)\s+(?:[\w-]+\s+)?(?:written|saved|stored|committed|pushed|published|posted"
    r"|sent|uploaded|appended|logged|recorded|added|kept|filled|updated|created|generated)|(?:goes|go|gets?) into"
    r"|ends? up in)\b")
SECRET_NEG_BEFORE_RE = re.compile(r"(?i)(?:\b(?:never|not|no|without|nothing|cannot|nor)\b|n['\u2019]t\b)(?!\s+(?:forget|forgets|forgot|hesitate|fail|fails|skip|skips|neglect|miss)\b)[^.;,]{0,12}$")
# A save verb right after one of these words is a noun: "the log", "plan of record".
SECRET_NOUN_USE = ("a", "an", "the", "of", "its", "this", "that", "these", "those", "your", "our", "their", "my",
                   "each", "every", "any", "one", "per", "own")
SECRET_QUOTE_RE = re.compile(r"\"[^\"]{0,240}\"|\u201c[^\u201d]{0,240}\u201d|\[[^\]]{0,300}\]\([^)]{0,300}\)")
SECRET_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[`*_<])|\|")
SECRET_CHAT_RE = re.compile(r"(?i)\b(?:in|into|to|as|of) (?:the |your |a )?(?:chat|reply|answer|response|conversation)\b"
                            r"|\b(?:to|for) the user\b")
# Trigger lists and lists of what the skill does not do name situations, not steps, so a save
# there is not a save of the skill.
SECRET_SKIP_HEADINGS = AUTHORING_HEADINGS + ("use when", "do not use", "do not use when", "not for")
SECRET_SKIP_RE = re.compile(r"\b(?:does not do|do not do|doesn t do|not for|out of scope|non goals"
                            r"|anti patterns|boundaries)\b")
# kind: (what the line does, the place the sentence names, group)
SECRET_KINDS = {
    "loaded": ("writes CLAUDE.md or another file that Claude Code loads", "that file", "loaded"),
    "memory": ("writes a memory", "the memory", "loaded"),
    "commit": ("makes a commit or writes its message", "the commit message", "shared"),
    "readme": ("writes a README", "the README", "shared"),
    "notes": ("writes notes", "the notes", "shared"),
    "report": ("writes a report", "the report", "shared"),
    "log": ("writes a log", "the log", "shared"),
    "transcript": ("writes a transcript", "the transcript", "shared"),
    "roadmap": ("writes a roadmap", "the roadmap", "shared"),
    "page": ("writes a page", "the page", "shared"),
    "message": ("writes a message", "the message", "shared"),
    "record": ("writes a record", "the record", "shared"),
    "file": ("writes a text file", "the file", "shared"),
    "service": ("sends data to an outside service", None, "send"),
    "request": ("sends a web request", None, "send"),
}


def _secret_texts(folder, body, offset, fname):
    """Yield (file name, lines, number of the first line) for the body of SKILL.md and the text files
    under references/."""
    yield fname, body, offset
    for root, dirs, files in os.walk(os.path.join(folder, "references")):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        for f in sorted(files):
            if not f.lower().endswith(SECRET_TEXT_EXT):
                continue
            full = os.path.join(root, f)
            try:
                with open(full, "rb") as fh:
                    raw = fh.read(1 << 20)
            except OSError:
                continue
            if b"\0" in raw:
                continue
            text = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
            yield os.path.relpath(full, folder).replace(os.sep, "/"), text.split("\n"), 1


def _secret_blocks(lines, offset):
    """Yield (text, line starts, inside a code fence, current heading) for each paragraph, list item,
    table row, heading and code line. Line starts maps character offsets of the text to file lines."""
    cur, fence, heading = [], None, ""

    def flush():
        text, starts = "", []
        for n, s in cur:
            if text:
                text += " "
            starts.append((len(text), n))
            text += s
        del cur[:]
        return text, starts

    for n, line in enumerate(lines):
        s = line.strip()
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            elif s:
                yield s, [(0, offset + n)], True, heading
            continue
        if m:
            if cur:
                yield flush() + (False, heading)
            fence = m.group(1)
            continue
        h = re.match(r"^ {0,3}#{1,6}\s+(.*)$", line)
        if (not s or h or s.startswith("|") or re.match(r"^([-*+]|\d+[.)])\s", s)) and cur:
            yield flush() + (False, heading)
        if h:
            title = re.sub(r"^(step|section|part)?\s*\d+(\.\d+)*[.):]?\s*", "", h.group(1).strip(), flags=re.I)
            heading = " ".join(re.sub(r"[^a-z0-9 ]+", " ", title.lower()).split())
            yield s, [(0, offset + n)], False, heading
            continue
        if not s:
            continue
        cur.append((offset + n, s))
        if s.startswith("|"):
            yield flush() + (False, heading)
    if cur:
        yield flush() + (False, heading)


def _secret_sentences(text, starts):
    """Yield (file line, sentence) for each sentence of a block."""
    pos, i = 0, 0
    for m in list(SECRET_SENTENCE_RE.finditer(text)) + [None]:
        end = m.start() if m else len(text)
        sentence = text[pos:end]
        if sentence.strip():
            while i + 1 < len(starts) and starts[i + 1][0] <= pos:
                i += 1
            yield starts[i][1], sentence
        if m:
            pos = m.end()


def _secret_noun(text):
    return SECRET_NOUN_RE.search(text) or SECRET_PAIR_RE.search(text)


def _secret_rule(sentence):
    """True when a sentence keeps a secret or a private value out, in any of the plain shapes. The
    first two shapes hold no noun of their own, so a secret noun must sit within 100 characters."""
    t = SECRET_NOT_NEEDED_RE.sub(" ", sentence)
    if SECRET_RULE_BARE.search(t):
        return True
    if not _secret_noun(t):
        return False
    for n, rx in enumerate(SECRET_RULE_SHAPES):
        for m in rx.finditer(t):
            if n > 1 or _secret_noun(t[max(0, m.start() - 100):m.end() + 100]):
                return True
    return False


def _secret_sink(sentence):
    """The kind of place a sentence saves or sends content to, or None."""
    t = SECRET_QUOTE_RE.sub(" ", sentence)
    for kind, rx in SECRET_SINK_WORDS:
        for m in rx.finditer(t):
            if not SECRET_NEG_BEFORE_RE.search(t[max(0, m.start() - 60):m.start()]):
                return kind
    for m in SAVE_VERB_RE.finditer(t):
        before = t[max(0, m.start() - 300):m.start()]
        prev = re.search(r"([A-Za-z]+)\W*$", before[-60:])
        if SECRET_NEG_BEFORE_RE.search(before[-60:]) or re.match(r"\s*\(", t[m.end():m.end() + 10]) or (
                prev and prev.group(1).lower() in SECRET_NOUN_USE):
            continue
        window = t[m.end():m.end() + SAVE_WINDOW]
        for kind, rx in SECRET_SINKS:
            d = rx.search(window)
            if d and not re.search(r"[.;:!?]\s", window[:d.start()]):
                if kind in ("report", "notes", "page") and SECRET_CHAT_RE.search(t):
                    continue
                return kind
        # "write the prompt there": the place is named earlier in the sentence
        if re.search(r"(?i)\b(?:there|in it|into it|to it)\b", window[:80]):
            for kind, rx in SECRET_SINKS:
                if rx.search(before):
                    return kind
    for kind, rx in SECRET_SINKS:
        for d in rx.finditer(t):
            if SECRET_PASSIVE_RE.match(t, d.end()):
                return kind
    return None


def _secret_into_loaded(sentence):
    """True when the sentence tells Claude to save a named secret into a file Claude Code loads."""
    t = SECRET_QUOTE_RE.sub(" ", sentence)
    for m in SAVE_VERB_RE.finditer(t):
        if SECRET_NEG_BEFORE_RE.search(t[max(0, m.start() - 60):m.start()]):
            continue
        window = t[m.end():m.end() + SAVE_WINDOW]
        d = SECRET_SINKS[0][1].search(window)
        if d and _secret_noun(window[:d.start()]):
            return True
    return False


def secrets_scan(folder, body, offset, fname="SKILL.md"):
    """Return (sinks, rules): the lines that save or send, as (file, line, kind, sentence), and the
    lines that keep secrets out, as (file, line, sentence). Fenced code in Markdown holds samples,
    so it can save or send but cannot state the rule."""
    sinks, rules = [], []
    for rel, lines, first in _secret_texts(folder, body, offset, fname):
        markdown = rel.lower().endswith((".md", ".markdown"))
        for block, starts, code, heading in _secret_blocks(lines, first):
            for n, sentence in _secret_sentences(block, starts):
                if not (markdown and code) and _secret_rule(sentence) and not _secret_into_loaded(sentence):
                    rules.append((rel, n, sentence))
                    continue
                if heading in SECRET_SKIP_HEADINGS or SECRET_SKIP_RE.search(heading):
                    continue
                kind = _secret_sink(sentence)
                if kind:
                    sinks.append((rel, n, kind, sentence))
    return sinks, rules


def check_secrets(rep, folder, body, offset, fname):
    sinks, rules = secrets_scan(folder, body, offset, fname)
    if not sinks or rules:
        return
    saves = [s for s in sinks if SECRET_KINDS[s[2]][2] != "send"]
    first = (saves or sinks)[0]
    what, place, group = SECRET_KINDS[first[2]]
    rep.warning("secrets-rule", "this line %s, and no line of SKILL.md or references/ keeps secrets out of what "
                "the skill saves or sends. Add one sentence at that step, such as: \"%s\"%s Leave the warning only "
                "when nothing the skill saves or sends can hold a secret or a private value, and say so in the "
                "hand-over." % (what, secret_sentence(group, place), _secret_more(sinks, first)), first[1], first[0])


def secret_sentence(group, place):
    """The sentence the warning offers. The self-test checks that the check reads it as a rule."""
    if group == "loaded":
        return ("Keep keys, tokens, passwords and connection strings out of %s, since later sessions read it; "
                "name the variable or the place that holds a value instead." % place)
    if group == "send":
        return ("The request takes its key from an environment variable and carries no other secret, and the "
                "step names the service that gets the data.")
    return ("Keep keys, tokens, passwords and connection strings out of %s, and machine paths and client names "
            "too where others read it; name the variable that holds a value instead." % place)


def _secret_more(sinks, first):
    others, seen = [], {first[:2]}
    for s in sinks:
        if s[:2] not in seen:
            seen.add(s[:2])
            others.append(s[:2])
    if not others:
        return ""
    where = " and ".join(", ".join("%s:%d" % o for o in others[:3]).rsplit(", ", 1))
    return " %d more line%s, such as %s." % (len(others), " saves or sends" if len(others) == 1
                                             else "s save or send", where)


# ---------------------------------------------------------------- running

def _has_skill_md(folder):
    try:
        return any(x.lower() == "skill.md" for x in os.listdir(folder))
    except OSError:
        return False


def _deeper_skill_md(folder, depth=2):
    """A SKILL.md up to depth levels below folder, as a path relative to it, or None."""
    for root, dirs, files in os.walk(folder):
        level = os.path.relpath(root, folder).count(os.sep) + (0 if root == folder else 1)
        if level > depth:
            dirs[:] = []
            continue
        dirs.sort()
        hit = next((f for f in sorted(files) if f.lower() == "skill.md"), None) if root != folder else None
        if hit:
            return os.path.relpath(os.path.join(root, hit), folder).replace(os.sep, "/")
    return None


def find_skill_folders(path):
    """Return (skill folders, subfolders that hold no skill) for a path, or None when it holds no skill."""
    if os.path.isfile(path):
        if os.path.basename(path).lower() == "skill.md":
            return [os.path.dirname(os.path.abspath(path))], []
        return None
    if not os.path.isdir(path):
        return None
    if _has_skill_md(path):
        return [path], []
    subs, empty = [], []
    for e in sorted(os.listdir(path)):
        full = os.path.join(path, e)
        if not os.path.isdir(full):
            continue
        if _has_skill_md(full):
            subs.append(full)
        elif not e.startswith(".") and e not in ("synced", "__pycache__", "node_modules"):
            empty.append(full)
    if not subs:
        return None
    return subs, empty


def not_a_skill(folder):
    rep = Report(folder)
    deeper = _deeper_skill_md(folder)
    msg = "this folder holds no SKILL.md, so Claude Code loads no skill from it"
    if deeper:
        msg += (". A SKILL.md sits deeper, at %s: move that folder's content up one level, the way an unpacked "
                "release folder needs" % deeper)
    rep.warning("not-a-skill", msg, None, "")
    return rep


def _sorted(findings):
    rank = {"error": 0, "warning": 1}
    return sorted(findings, key=lambda f: (rank[f["level"]], f["line"] or 0))


def print_plain(reports, loader_name):
    for rep in reports:
        title = rep.info.get("name_shown") or os.path.basename(os.path.abspath(rep.folder))
        print("%s  (%s)" % (title, rep.folder))
        for f in _sorted(rep.findings):
            where = f["file"] + (":%d" % f["line"] if f["line"] else "")
            print("  %-7s  %s  %s" % (f["level"], where or "-", f["message"]))
        if "description" in rep.info:
            d = rep.info["description"]
            print("  info     description as YAML reads it (%d characters): %s"
                  % (len(d), " ".join(d.split())))
        if "listing_text" in rep.info:
            print("  info     with no frontmatter read, the listing describes the skill by the first line: %s"
                  % rep.info["listing_text"])
        if "invocation" in rep.info:
            print("  info     %s" % rep.info["invocation"])
        if "body_lines" in rep.info:
            print("  info     body: %d lines, about %d words" % (rep.info["body_lines"], rep.info["body_words"]))
        if "python_skipped" in rep.info:
            print("  info     %d Python file(s) under fixtures, templates or assets were not compiled"
                  % rep.info["python_skipped"])
        e, w = rep.count("error"), rep.count("warning")
        print("  result   %d error%s, %d warning%s" % (e, "" if e == 1 else "s", w, "" if w == 1 else "s"))
    if len(reports) > 1:
        e = sum(r.count("error") for r in reports)
        w = sum(r.count("warning") for r in reports)
        print("checked %d folders: %d errors, %d warnings" % (len(reports), e, w))
    print("frontmatter read with: %s" % loader_name)


def as_json(reports, loader_name):
    out = {"validator": "validate_skill.py %s" % VERSION, "reader": loader_name, "skills": []}
    for rep in reports:
        item = {"folder": rep.folder, "errors": rep.count("error"), "warnings": rep.count("warning"),
                "findings": _sorted(rep.findings)}
        for key in ("description", "listing_text", "invocation", "body_lines", "body_words", "python_skipped"):
            if key in rep.info:
                item[key] = rep.info[key]
        out["skills"].append(item)
    out["errors"] = sum(r.count("error") for r in reports)
    out["warnings"] = sum(r.count("warning") for r in reports)
    return json.dumps(out, indent=1, ensure_ascii=True)


def run(paths, want_json, force_builtin=False):
    loader_name, load = get_loader(force_builtin)
    folders, empty = [], []
    for p in paths:
        found = find_skill_folders(p)
        if found is None:
            msg = "validate_skill: %s is not a skill folder and holds none (no SKILL.md found)" % p
            deeper = _deeper_skill_md(p) if os.path.isdir(p) else None
            if deeper:
                msg += "; there is one deeper, at %s" % deeper
            sys.stderr.write(msg + "\n")
            return 2
        folders.extend(found[0])
        empty.extend(found[1])
    reports = [check_skill(f, loader_name, load) for f in folders] + [not_a_skill(f) for f in empty]
    if want_json:
        print(as_json(reports, loader_name))
    else:
        print_plain(reports, loader_name)
    return 1 if any(r.count("error") for r in reports) else 0


def _setup_streams():
    """Write UTF-8 into a pipe or a file; a console keeps its own encoding. Text a stream cannot
    hold is written as an escape, never dropped."""
    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, "reconfigure"):
            continue
        try:
            if not stream.isatty() and not os.environ.get("PYTHONIOENCODING"):
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
            else:
                stream.reconfigure(errors="backslashreplace")
        except (ValueError, OSError):
            pass


def main(argv):
    _setup_streams()
    args = list(argv)
    if args == ["--selftest"]:
        return selftest()
    if not args or "-h" in args or "--help" in args:
        sys.stdout.write(__doc__.lstrip())
        return 0 if args else 2
    want_json = "--json" in args
    paths = [a for a in args if a != "--json"]
    bad = [a for a in paths if a.startswith("--")]
    if bad or not paths:
        sys.stderr.write("validate_skill: unknown option %s; see --help\n" % (bad[0] if bad else "(no folder)"))
        return 2
    return run(paths, want_json)


# ---------------------------------------------------------------- self-test

GOOD = '---\nname: %s\ndescription: "Counts words in Markdown files. Use when asked for a word count."\n---\n\nRun the count.\n'


def _case_files():
    long_body = "\n".join("Line %d of the steps." % i for i in range(520))
    # two names written as code spans, like the last group of CLAUDE_CODE_NAMES
    taken, near = "`ship` `shipping-labels`".replace("`", "").split()
    cases = [
        ("clean", "tally", {"SKILL.md": GOOD % "tally"}, []),
        ("hash cut", "linkcheck", {"SKILL.md": "---\nname: linkcheck\ndescription: Finds missing files, and #anchor links "
                                   "to missing headings. Use when asked to check links.\n---\nBody.\n"},
         [("error", "description-cut"), ("warning", "description-no-when")]),
        ("hash comment", "tally", {"SKILL.md": "---\nname: tally\ndescription: Counts words. Use when asked. # keep short\n---\nBody.\n"},
         [("error", "description-cut")]),
        ("hash and space", "tally", {"SKILL.md": "---\nname: tally\ndescription: Checks C # files for style. Use when asked to lint.\n---\nBody.\n"},
         [("error", "description-cut"), ("warning", "description-no-when")]),
        ("hash on next line", "tally", {"SKILL.md": "---\nname: tally\ndescription: Counts words. Use when asked\n  #headings too\n---\nBody.\n"},
         [("error", "description-cut")]),
        ("colon", "tally", {"SKILL.md": "---\nname: tally\ndescription: Totals: counts the words in each file\n---\nBody.\n"},
         [("error", "description-colon")]),
        ("no frontmatter", "tally", {"SKILL.md": "# Tally\n---\nname: tally\ndescription: \"Counts. Use when asked.\"\n---\n"},
         [("error", "no-frontmatter")]),
        ("unclosed", "tally", {"SKILL.md": "---\nname: tally\ndescription: \"Counts. Use when asked.\"\n"},
         [("error", "unclosed-frontmatter")]),
        ("wrong case", "tally", {"skill.md": GOOD % "tally"}, [("error", "wrong-case-file")]),
        ("mismatch", "tally", {"SKILL.md": GOOD % "word-tally"}, [("warning", "name-folder-mismatch")]),
        ("mismatch in a plugin", "kit2/skills/review", {"SKILL.md": GOOD % "fancy",
                                                        "../../.claude-plugin/plugin.json": '{"name": "kit2"}\n'}, []),
        ("bad name", "Tally_Words", {"SKILL.md": GOOD % "Tally_Words"}, [("error", "name-invalid")]),
        ("reserved", "claude-tally", {"SKILL.md": GOOD % "claude-tally"}, [("warning", "name-reserved")]),
        ("reserved only as a word", "claudette-tally", {"SKILL.md": GOOD % "claudette-tally"}, []),
        ("anthropic-skills", "anthropic-skills", {"SKILL.md": GOOD % "anthropic-skills"},
         [("error", "name-anthropic-skills"), ("error", "name-anthropic-skills")]),
        ("skill md is a folder", "tally", {"SKILL.md/notes.txt": "x\n"}, [("error", "no-skill-md")]),
        ("utf-16", "tally", {"SKILL.md": (GOOD % "tally").encode("utf-16")}, [("warning", "utf16")]),
        ("line separator", "tally", {"SKILL.md": "---\nname: tally\ndescription: Counts words.\u2028Use when asked.\n---\n"},
         [("warning", "yaml-break"), ("error", "yaml-error")]),
        ("control character", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts words.\x07 Use when asked."\n---\n'},
         [("error", "yaml-char")]),
        ("duplicate key", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                    'description: "Counts words. Use when asked."\n---\n'},
         [("error", "duplicate-key")]),
        ("backslash escape", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Reads C:\\Uploads\\docs. Use when asked."\n---\n'},
         [("error", "yaml-error")]),
        ("closing line missing", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n\nRun.\n\n---\n\nMore.\n'},
         [("error", "yaml-error")]),
        ("broad description", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Formats code. Use whenever you edit '
                                        'files in this repo."\n---\n'}, [("warning", "description-broad")]),
        ("too long", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Use when asked. %s"\n---\n' % ("x" * 1100)},
         [("error", "description-too-long")]),
        ("angle", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts words in [file]. Use when asked for <file> totals."\n---\n'},
         [("warning", "description-angle-brackets")]),
        ("empty description", "tally", {"SKILL.md": "---\nname: tally\ndescription:\n---\nBody.\n"},
         [("error", "description-missing")]),
        ("list description", "tally", {"SKILL.md": "---\nname: tally\ndescription: [a, b]\n---\nBody.\n"},
         [("error", "description-not-text")]),
        ("broad tools", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                  'allowed-tools: Read, Edit, Write, Bash(git log *)\n---\n'},
         [("warning", "tools-unscoped"), ("warning", "tools-broad")]),
        ("narrow tools", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                   'allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/tally.py *)\n---\n'
                                   'Run `python3 ${CLAUDE_SKILL_DIR}/scripts/tally.py docs`.\n',
                                   "scripts/tally.py": "print('ok')\n"}, []),
        ("rule matches no command", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                              'allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/tally.py *)\n---\n'
                                              'Run `python3 "${CLAUDE_SKILL_DIR}/scripts/tally.py" docs`.\n',
                                              "scripts/tally.py": "print('ok')\n"}, [("warning", "tools-unmatched")]),
        ("variable in a PowerShell rule", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                                    'allowed-tools: PowerShell(python ${CLAUDE_SKILL_DIR}/scripts/tally.py *)\n'
                                                    '---\nRun `python ${CLAUDE_SKILL_DIR}/scripts/tally.py docs`.\n',
                                                    "scripts/tally.py": "print('ok')\n"}, [("warning", "tools-var")]),
        ("program rules", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                    'allowed-tools: Bash(python3 *) Bash(sh -c *) Bash(git log *) Read(./**)\n---\n'},
         [("warning", "tools-broad"), ("warning", "tools-unscoped")]),
        ("colon form", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                 'allowed-tools: Bash(git log:*)\n---\n'}, []),
        ("missing script", "tally", {"SKILL.md": GOOD % "tally" + 'Run `python3 "${CLAUDE_SKILL_DIR}/scripts/count.py" docs`.\n'},
         [("error", "missing-file")]),
        ("path from the project root", "tally", {"SKILL.md": GOOD % "tally" + "Run python3 .claude/skills/tally/t.py\n",
                                                 "t.py": "print('ok')\n"}, [("warning", "skill-path")]),
        ("model invocation off", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                           'disable-model-invocation: true\n---\n'}, []),
        ("list tools", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                 'allowed-tools:\n  - Bash\n  - "Bash(git diff *)"\n---\n'},
         [("warning", "tools-broad")]),
        ("plugin root", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n---\n'
                                  'Run python3 ${CLAUDE_PLUGIN_ROOT}/scripts/tally.py\n'},
         [("warning", "plugin-root")]),
        ("plugin root named in prose", "tally", {"SKILL.md": GOOD % "tally" + "Claude Code replaces "
                                                 "${CLAUDE_PLUGIN_ROOT} only in plugin skills.\n"}, []),
        ("plugin root in a plugin", "kit/skills/tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                              '---\nRun python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/tally.py\n',
                                              "../../.claude-plugin/plugin.json": '{"name": "kit"}\n'}, []),
        ("authoring", "tally", {"SKILL.md": GOOD % "tally" + "\n## When to Use\n\nx\n\n## Trigger Examples\n\nx\n\n"
                                "## 6. Output Rubric\n\nx\n\n## Installation\n\nx\n\n## Sources\n\nx\n\n"
                                "## When Not to Use\n\nx\n\n## Test Notes\n\nx\n\n## Maintenance\n\nx\n\n"
                                "## Install and hand over\n\nx\n```\n## Sources\n```\n"},
         [("warning", "authoring-heading")] * 8),
        ("links", "tally", {"SKILL.md": GOOD % "tally" + "\nSee [ok](references/ok.md), [gone](references/gone.md), "
                            "[web](https://example.com), [anchor](#top) and `[code](nowhere.md)`.\n"
                            "Also [case](References/OK.md).\n```\n[fenced](nowhere.md)\n```\n",
                            "references/ok.md": "ok\n"},
         [("error", "dead-link"), ("error", "dead-link")]),
        ("python", "tally", {"SKILL.md": GOOD % "tally", "scripts/good.py": "print('ok')\n",
                             "scripts/bad.py": "def broken(:\n    pass\n"},
         [("error", "python-syntax")]),
        ("python fixtures", "tally", {"SKILL.md": GOOD % "tally", "scripts/good.py": "print('ok')\n",
                                      "tests/fixtures/broken.py": "def broken(:\n", "assets/t.py": "def {{ n }}():\n",
                                      "tests/test_bad.py": "def broken(:\n"},
         [("warning", "python-syntax")]),
        ("link kinds", "tally", {"SKILL.md": GOOD % "tally" + "\n[^1]: A note.\n<!-- later: [x](todo.md) -->\n"
                                 "Write [version](compare-url) lines.\nSee [the guide](my guide.md) and [rules](../CLAUDE.md).\n",
                                 "my guide.md": "x\n"},
         [("warning", "link-placeholder"), ("warning", "link-space"), ("warning", "link-outside")]),
        ("bom", "tally", {"SKILL.md": "\ufeff" + GOOD % "tally"}, [("warning", "bom")]),
        ("long body", "tally", {"SKILL.md": GOOD % "tally" + long_body}, [("warning", "body-long")]),
        ("large body", "tally", {"SKILL.md": GOOD % "tally" + "\n".join("Step %d." % i for i in range(240))},
         [("warning", "body-size")]),
        ("unknown field", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\n'
                                    'disable_model_invocation: true\n---\n'},
         [("warning", "unknown-field")]),
        ("no when", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Helps with words."\n---\n'},
         [("warning", "description-no-when")]),
        ("folded", "tally", {"SKILL.md": "---\nname: tally\ndescription: >\n  Counts words.\n  Use when asked.\n---\n"}, []),
        ("single quotes", "tally", {"SKILL.md": "---\nname: tally\ndescription: 'Counts the project''s words. Use when asked.'\n---\n"}, []),
        ("multi-line plain", "tally", {"SKILL.md": "---\nname: tally\ndescription: Counts words in docs.\n  Use when asked for a count.\n---\n"}, []),
        ("unclosed bracket", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\nmetadata: {a: b\n---\n'},
         [("error", "yaml-error")]),
        ("not a map", "tally", {"SKILL.md": "---\n- a\n- b\n---\n"}, [("error", "not-a-mapping")]),
        ("compatibility", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Counts. Use when asked."\ncompatibility: "%s"\n---\n' % ("y" * 600)},
         [("error", "compatibility-too-long")]),
        ("synced folder", "synced", {"SKILL.md": GOOD % "synced"}, [("error", "folder-reserved")]),
        ("not utf-8", "tally", {"SKILL.md": b"---\nname: tally\ndescription: \"caf\xe9. Use when asked.\"\n---\n"},
         [("error", "not-utf8")]),
        ("listing cut", "tally", {"SKILL.md": '---\nname: tally\ndescription: "Use when asked. %s"\nwhen_to_use: "%s"\n---\n'
                                  % ("d" * 900, "w" * 700)}, [("warning", "listing-cut")]),
        ("no name", "tally", {"SKILL.md": '---\ndescription: "Counts. Use when asked."\n---\n'}, [("warning", "name-missing")]),
        ("tab", "tally", {"SKILL.md": "---\nname: tally\ndescription: Counts\twords. Use when asked.\n---\n"}, [("error", "yaml-error")]),
        ("skill dir form", "tally", {"SKILL.md": GOOD % "tally" + "Run python3 $CLAUDE_SKILL_DIR/scripts/t.py\n"},
         [("warning", "skill-dir-form")]),
        # the secrets rule: a skill that saves or sends needs one line that keeps secrets out
        ("saves with no secrets rule", "notes", {"SKILL.md": GOOD % "notes" + "Write the summary to notes.md after "
                                                 "each run.\n"}, [("warning", "secrets-rule")]),
        ("saves with a secrets rule", "notes", {"SKILL.md": GOOD % "notes" + "Write the summary to notes.md after each "
                                                "run.\nNever write a key, a token or a password into the notes.\n"}, []),
        ("saves nothing", "tally", {"SKILL.md": GOOD % "tally" + "Count the words and print the total in the chat.\n"}, []),
        ("secrets rule worded as leave out", "notes", {"SKILL.md": GOOD % "notes" + "Append each finding to the "
                                                       "report.\nLeave out secrets, machine paths and client names.\n"}, []),
        ("secrets rule worded as redact", "notes", {"SKILL.md": GOOD % "notes" + "Commit the change with a short "
                                                    "message.\nRedact any API key or password before you write the "
                                                    "message.\n"}, []),
        ("secrets rule worded as no X goes into", "notes", {"SKILL.md": GOOD % "notes" + "Save a memory of the "
                                                            "decisions.\nNo credential goes into the memory: name the "
                                                            "variable that holds it.\n"}, []),
        ("secrets rule in a reference file", "notes", {"SKILL.md": GOOD % "notes" + "Write the report to report.md. "
                                                       "Read references/rules.md first.\n",
                                                       "references/rules.md": "Keep tokens, keys and passwords out of "
                                                       "the report.\n"}, []),
        ("sends with no secrets rule", "notes", {"SKILL.md": GOOD % "notes" + "Post the result with `curl -H "
                                                 "\"Authorization: Bearer $HOOK_TOKEN\" https://hooks.example.com/x`.\n"},
         [("warning", "secrets-rule")]),
        ("save in a reference file", "notes", {"SKILL.md": GOOD % "notes" + "Follow the steps in references/steps.md.\n",
                                               "references/steps.md": "# Steps\n\nWrite the release notes to "
                                               "CHANGELOG.md.\n"}, [("warning", "secrets-rule")]),
        ("save named before the verb", "notes", {"SKILL.md": GOOD % "notes" + "When the project keeps a prompt log in "
                                                 "prompts.md, write the new prompt there.\n"},
         [("warning", "secrets-rule")]),
        ("CLAUDE.md save with no secrets rule", "notes", {"SKILL.md": GOOD % "notes" + "Add the lesson to CLAUDE.md as "
                                                          "a lab note.\n"}, [("warning", "secrets-rule")]),
        ("a key that is not needed is no rule", "notes", {"SKILL.md": GOOD % "notes" + "Write the report to report.md."
                                                          "\nNo API key is needed for this step.\n"},
         [("warning", "secrets-rule")]),
        ("model tokens are no secret", "notes", {"SKILL.md": GOOD % "notes" + "Write the report to report.md.\nNever "
                                                 "write more than 2,000 tokens into the report.\n"},
         [("warning", "secrets-rule")]),
        ("a sample output is no rule", "notes", {"SKILL.md": GOOD % "notes" + "Write the commit message.\n\n```\n- Added "
                                                 ".gitignore to keep secrets out of git\n```\n"},
         [("warning", "secrets-rule")]),
        ("a save in a trigger list", "notes", {"SKILL.md": GOOD % "notes" + "\n## When to use\n\n- Write the weekly "
                                               "report.\n"}, [("warning", "authoring-heading")]),
        ("a save the skill never makes", "notes", {"SKILL.md": GOOD % "notes" + "Never write the report to disk.\n"}, []),
        ("a key asked for is no rule", "notes", {"SKILL.md": GOOD % "notes" + "Ask for the user's API key before the "
                                                 "first call. Write the answers to notes.md.\n"}, [("warning", "secrets-rule")]),
        ("a copy into CLAUDE.local.md", "notes", {"SKILL.md": GOOD % "notes" + "Copy the connection string into "
                                                  "CLAUDE.local.md.\n"}, [("warning", "secrets-rule")]),
        ("a send to a web address", "notes", {"SKILL.md": GOOD % "notes" + "Send the results to "
                                              "https://hooks.example.com/x.\n"}, [("warning", "secrets-rule")]),
        ("a summary in the chat", "tally", {"SKILL.md": GOOD % "tally" + "Create a summary of the changes and show it "
                                            "to the user.\n"}, []),
        ("secrets rule worded as must not contain", "notes", {"SKILL.md": GOOD % "notes" + "Write the summary to "
                                                              "notes.md.\nThe notes must not contain any API key.\n"}, []),
        # a name that Claude Code uses gets one warning; a longer name that holds one gets none
        ("name of a bundled skill", "doctor", {"SKILL.md": GOOD % "doctor"}, [("warning", "name-in-use")]),
        ("name of a built-in command", "usage", {"SKILL.md": GOOD % "usage"}, [("warning", "name-in-use")]),
        ("name that the commit instructions look for", "simplify", {"SKILL.md": GOOD % "simplify"},
         [("warning", "name-in-use")]),
        ("name that does not load", taken, {"SKILL.md": GOOD % taken}, [("warning", "name-in-use")]),
        ("longer name that holds a bundled skill", "my-run", {"SKILL.md": GOOD % "my-run"}, []),
        ("longer name that holds a commit name", "verify-invoices", {"SKILL.md": GOOD % "verify-invoices"}, []),
        ("longer name that holds a name that does not load", near, {"SKILL.md": GOOD % near}, []),
        ("folder name that Claude Code uses", "verify", {"SKILL.md": '---\ndescription: "Counts. Use when asked."\n---\n'},
         [("warning", "name-missing"), ("warning", "name-in-use")]),
        ("folder name that Claude Code uses, with another name", "verify", {"SKILL.md": GOOD % "tally"},
         [("warning", "name-folder-mismatch"), ("warning", "name-in-use")]),
        ("name that Claude Code uses, in a plugin", "kit3/skills/run", {"SKILL.md": GOOD % "run",
                                                                       "../../.claude-plugin/plugin.json": '{"name": "kit3"}\n'}, []),
    ]
    return cases


def _write_case(root, folder, files):
    base = os.path.join(root, folder)
    os.makedirs(base)
    for rel, content in files.items():
        full = os.path.join(base, rel)
        if not os.path.isdir(os.path.dirname(full)):
            os.makedirs(os.path.dirname(full))
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        with open(full, "wb") as fh:
            fh.write(data)
    return base


def selftest():
    loaders = [get_loader(True)]
    first = get_loader(False)
    if first[0] != loaders[0][0]:
        loaders.insert(0, first)
    failures, checks = [], 0
    root = tempfile.mkdtemp(prefix="validate_skill_")
    try:
        for n, (label, folder, files, expected) in enumerate(_case_files()):
            case_root = os.path.join(root, "c%02d" % n)
            os.makedirs(case_root)
            path = _write_case(case_root, folder, files)
            by_reader = []
            for loader_name, load in loaders:
                rep = check_skill(path, loader_name, load)
                got = sorted((f["level"], f["code"]) for f in rep.findings)
                by_reader.append(sorted((f["level"], f["code"], f["line"] or 0) for f in rep.findings))
                checks += 1
                if got != sorted(expected):
                    failures.append("%s [%s]: expected %s, got %s" % (label, loader_name, sorted(expected), got))
                if label == "folded" and rep.info.get("description") != "Counts words. Use when asked.\n":
                    failures.append("folded [%s]: read %r" % (loader_name, rep.info.get("description")))
                if label == "multi-line plain" and rep.info.get("description") != \
                        "Counts words in docs. Use when asked for a count.":
                    failures.append("multi-line [%s]: read %r" % (loader_name, rep.info.get("description")))
                if label == "hash cut" and not rep.info.get("description", "").endswith("missing files, and"):
                    failures.append("hash cut [%s]: read %r" % (loader_name, rep.info.get("description")))
                if label == "model invocation off" and "invocation" not in rep.info:
                    failures.append("model invocation off [%s]: no info line" % loader_name)
                if label == "python fixtures" and rep.info.get("python_skipped") != 2:
                    failures.append("python fixtures [%s]: skipped %r" % (loader_name, rep.info.get("python_skipped")))
                if label == "backslash escape" and "backslash" not in rep.findings[0]["message"]:
                    failures.append("backslash escape [%s]: no hint" % loader_name)
                if label == "plugin root" and not all(part in rep.findings[0]["message"]
                                                      for part in ("In a project skill", "plugin with no manifest")):
                    failures.append("plugin root [%s]: the warning does not name both cases" % loader_name)
                named = [f["message"] for f in rep.findings if f["code"] == "name-in-use"]
                parts = {"name of a bundled skill": "replaces the bundled `/doctor`",
                         "name of a built-in command": "In a local terminal session",
                         "name that the commit instructions look for": "right before each commit",
                         "name that does not load": "does not load a skill",
                         "folder name that Claude Code uses": "the folder name 'verify'",
                         "folder name that Claude Code uses, with another name": "the folder name 'verify'"}
                if label in parts and not (len(named) == 1 and parts[label] in named[0] and "2026-12-02" in named[0]):
                    failures.append("%s [%s]: the warning lacks the text of its group" % (label, loader_name))
                hits = [(f["file"], f["line"], f["message"]) for f in rep.findings if f["code"] == "secrets-rule"]
                places = {"saves with no secrets rule": ("SKILL.md", 7), "save in a reference file":
                          ("references/steps.md", 3), "a sample output is no rule": ("SKILL.md", 7)}
                if label in places and [h[:2] for h in hits] != [places[label]]:
                    failures.append("%s [%s]: the warning names %r" % (label, loader_name, [h[:2] for h in hits]))
                if label == "saves with no secrets rule" and not any("Leave the warning" in h[2] for h in hits):
                    failures.append("%s [%s]: the warning does not say when to leave it" % (label, loader_name))
                if label == "sends with no secrets rule" and any("HOOK_TOKEN" in h[2] for h in hits):
                    failures.append("%s [%s]: the warning quotes the line" % (label, loader_name))
                if label == "CLAUDE.md save with no secrets rule" and not any("later sessions" in h[2] for h in hits):
                    failures.append("%s [%s]: the warning does not name the loaded file" % (label, loader_name))
            if len(by_reader) == 2:
                checks += 1
                if by_reader[0] != by_reader[1]:
                    failures.append("%s: the readers disagree: %s and %s" % (label, by_reader[0], by_reader[1]))
        # the sentence the secrets warning offers must pass the check it comes from
        for group, place in (("loaded", "that file"), ("send", None), ("shared", "the notes")):
            checks += 1
            if not _secret_rule(secret_sentence(group, place)):
                failures.append("secrets-rule: the sentence offered for %s is no rule to the check" % group)
        # the names Claude Code uses: each name once, in the form a skill name can have, with one warning
        checks += 1
        listed = [n for group in CLAUDE_CODE_NAMES.values() for n in group]
        if len(listed) != len(set(listed)) or not all(NAME_RE.match(n) for n in listed):
            failures.append("name-in-use: a listed name is there twice or is no valid skill name")
        for one in listed:
            probe = Report("")
            check_name_in_use(probe, one, None, "SKILL.md", "name")
            if [f["code"] for f in probe.findings] != ["name-in-use"]:
                failures.append("name-in-use: the listed name %s gets no warning" % one)
        # whole runs: exit codes and the folder-of-skills mode
        multi = os.path.join(root, "skills")
        _write_case(multi, "tally", {"SKILL.md": GOOD % "tally"})
        _write_case(multi, "broken", {"SKILL.md": "no frontmatter\n"})
        _write_case(multi, "notes", {"README.md": "x\n"})
        _write_case(multi, "zipped", {"zipped-0.1.0/SKILL.md": GOOD % "zipped"})
        deep = os.path.join(root, "deep")
        _write_case(deep, "one", {"tally/SKILL.md": GOOD % "tally"})
        quiet = io.StringIO()
        saved = sys.stdout, sys.stderr
        try:
            sys.stdout, sys.stderr = quiet, io.StringIO()
            codes = [run([os.path.join(multi, "tally")], False), run([multi], False),
                     run([os.path.join(root, "missing-folder")], False), run([deep], False)]
            err = sys.stderr.getvalue()
            run([multi], True)
        finally:
            sys.stdout, sys.stderr = saved
        checks += 5
        if codes != [0, 1, 2, 2]:
            failures.append("exit codes: expected [0, 1, 2, 2], got %s" % codes)
        if "one/tally/SKILL.md" not in err:
            failures.append("a SKILL.md two levels down is not named: %r" % err)
        try:
            data = json.loads(quiet.getvalue()[quiet.getvalue().rfind('{\n "validator"'):])
            kinds = sorted(f["code"] for s in data["skills"] for f in s["findings"])
            if len(data["skills"]) != 4 or data["errors"] != 1 or kinds.count("not-a-skill") != 2:
                failures.append("json: unexpected content %s" % kinds)
            if not any("zipped-0.1.0/SKILL.md" in f["message"] for s in data["skills"] for f in s["findings"]):
                failures.append("json: the deeper SKILL.md is not named")
        except ValueError:
            failures.append("json: output does not parse")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    names = " and ".join(n for n, _ in loaders)
    if failures:
        print("selftest: %d of %d checks failed (%s)" % (len(failures), checks, names))
        for f in failures:
            print("  " + f)
        return 1
    print("selftest: %d checks passed with %s" % (checks, names))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
