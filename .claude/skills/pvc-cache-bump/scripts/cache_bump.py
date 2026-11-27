#!/usr/bin/env python3
"""pvc-cache-bump: put one fresh ?v= token on every local CSS, JS and favicon
reference in the HTML pages of a static site. Then check that it missed none.

Usage:
  python3 cache_bump.py --root SITE [--token TOKEN] [--dry-run | --check]
                        [--exclude FOLDER]
  python3 cache_bump.py --version
Give --exclude once for each folder.

Options:
  --root SITE       The folder of the site. Required. The script never falls
                    back to the current folder.
  --token TOKEN     Use this token. It holds 1 to 32 letters, digits, dots,
                    dashes or underscores. No reference in the site may hold
                    it yet.
  --dry-run         Do everything a bump does, but write nothing.
  --check           Write nothing. List the tokens that the references hold,
                    then end with uniform or DRIFT. Takes no --token.
  --exclude FOLDER  Do not read this folder. A value with no slash is a
                    folder name, and it matches at any depth. A value with a
                    slash, a leading ./ or an end slash is a path from the
                    root. A backslash counts as a slash. An absolute path
                    must point inside the root. Each value must match a
                    folder that the walk meets, in the letter case of that
                    folder. Else the script stops with an error before it
                    reads or writes a page.
  --version         Print the version.

The token: without --token it is today as YYYYMMDD. When the site holds that
token, the script adds a suffix: a to z, then aa to zz. When the site holds a
token of that shape with a later date, the new token goes on from that date.

A reference is the href or src in the opening tag of a link or script
element. Its value must end in .css, .js or .mjs. The href of a link whose
rel holds the word icon counts too, for any file type. Letter case does not
matter. The value may be in double quotes, in single quotes or bare. The
attribute name must be whole, so data-src is no reference. A value is not
local when it starts with a scheme (https:, data:), with two slashes or with
#. A browser reads a backslash at the start as a slash. It also drops tabs
and line breaks from a URL. The script does the same before it decides.

The script reads no tag inside a comment. Nor does it read one in the body of
a script, style, textarea, title, xmp, iframe, noembed, noframes or plaintext
element. A script body ends where a browser ends it, also when it holds <!--
and a script tag. In svg and math, a slash before the > means no body, and a
CDATA section runs to its ]]>. The parts of svg and math that hold HTML
follow the HTML rules: foreignObject, desc and title in svg, and mi, mo, mn,
ms, mtext and an annotation-xml for HTML in math.

A pre, code or listing element counts as a code sample. Its tags are no
references when its own end tag closes it. Such an element also ends at the
end tag of a block that holds it, such as p, li, td or div, or at the end of
the page. Then its tags count, since a browser closes it sooner.

The query: a reference with no query gets ?v=TOKEN. In a query with a v
parameter only the v value changes. Every other parameter and the part after
# stay. An &, a ; or an ampersand written as a character reference, such as
&amp; or &#38;, splits two parameters. The page keeps the form it uses. A
query with no v parameter is a foreign query. The script leaves it as it is
and lists it.

Pages are the files under the root that end in .html or .htm, in any letter
case. The script does not read these folders, in any letter case: .git,
.claude, node_modules, .vscode, __pycache__, .venv, venv, htmlcov and
site-packages. Nor does it read an --exclude folder or a linked folder.

The script reads and writes pages as bytes. Only the tokens change, so line
ends, a UTF-8 byte order mark and all other bytes stay. The script skips a
page that has a UTF-16 or UTF-32 byte order mark or a NUL byte, or that is a
link. It also skips a page that needs a change but that it cannot write, in
a dry run too: a page that is gone or read-only, or one in a read-only
folder. On Windows it tests the right to write a page: it opens the page for
writing, writes nothing and closes it. The script writes a page to a temp
file in its own folder, then reads the page once more. When the page changed
since the first read, the script keeps it as it is and skips it. Else the
temp file replaces the page. The mode bits stay, and on Windows the hidden
and system bits stay too. The script does not write a page whose bytes stay
the same. A run lists each temp file of this tool that it finds in the site.

After a bump the script reads the pages again from disk. Every reference
that can take a token and does not hold the new one is a straggler.

Exit codes:
  0  a bump or dry run with no problem, or a check that says uniform
  1  a check that says DRIFT, or nothing to bump
  2  a failure: the root is no folder, a wrong --token or --exclude, no
     suffix left, a page or folder that the script skipped, or stragglers.
     A wrong option gives 2 as well.
A check that skipped a page or a folder ends with DRIFT and exits with 2. A
bump or dry run that skipped one and found no reference ends with "nothing
to bump in the pages read" and exits with 2. The report goes to stdout.
Errors go to stderr.

Limits: this tool does not version imports inside CSS and JS files, such as
@import, url() and import lines. It does not version srcset, inline styles,
or pages that a build tool makes. It leaves a link or script tag in a closed
pre or code element alone, though a browser loads it. A dry run may not see
that another program holds a page open, or on Windows that the rights of a
folder forbid new files. A bare value gets its token without quotes, so a
validator may flag the = in it.
"""
import argparse
import errno
import os
import re
import stat
import string
import sys
from datetime import date, datetime

VERSION = "1.1.0"

SKIP_DIRS = {".git", ".claude", "node_modules", ".vscode", "__pycache__",
             ".venv", "venv", "htmlcov", "site-packages"}
PAGE_ENDS = (".html", ".htm")
ASSET_ENDS = (".css", ".js", ".mjs")
# The body of these elements is text up to their end tag. The body of
# plaintext runs to the end of the page. Script has rules of its own.
RAW_TAGS = {"style", "textarea", "title", "xmp", "iframe", "noembed",
            "noframes", "plaintext"}
# These elements hold code samples. See Soft.
SOFT_TAGS = {"pre", "code", "listing"}
# Blocks whose end tag also ends a pre, code or listing element inside them.
BLOCK_TAGS = {"p", "li", "dd", "dt", "td", "th", "tr", "thead", "tbody",
              "tfoot", "table", "caption", "div", "blockquote", "section",
              "article", "aside", "nav", "main", "header", "footer",
              "figure", "figcaption", "details", "summary", "dialog", "form",
              "fieldset", "ul", "ol", "dl", "menu", "address", "center",
              "hgroup", "search", "h1", "h2", "h3", "h4", "h5", "h6"}
# Svg and math hold foreign content. These start tags end it.
FOREIGN_TAGS = {"svg", "math"}
LEAVE_FOREIGN = {"b", "big", "blockquote", "body", "br", "center", "code",
                 "dd", "div", "dl", "dt", "em", "embed", "h1", "h2", "h3",
                 "h4", "h5", "h6", "head", "hr", "i", "img", "li", "listing",
                 "menu", "meta", "nobr", "ol", "p", "pre", "ruby", "s",
                 "small", "span", "strong", "strike", "sub", "sup", "table",
                 "tt", "u", "ul", "var"}
# A font tag with one of these attributes ends foreign content too.
FONT_ATTRS = ("color", "face", "size")
# A browser reads the inside of these svg and math elements as HTML.
SVG_POINTS = {"foreignobject", "desc", "title"}
MATH_POINTS = {"mi", "mo", "mn", "ms", "mtext"}
HTML_ENCODINGS = ("text/html", "application/xhtml+xml")
SPACE = " \t\n\r\f"
LETTERS = string.ascii_letters
TOKEN_ARG_RE = re.compile(r"[A-Za-z0-9._-]{1,32}")
DATE_TOKEN_RE = re.compile(r"([0-9]{8})([a-z]{0,2})")
SCHEME_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
SPACES_RE = re.compile(r"[ \t\n\r\f]+")
SHORT_COMMENT_RE = re.compile(r"<!-{2}-?>")
COMMENT_END_RE = re.compile(r"-{2}!?>")
SCRIPT_MARK_RE = re.compile(r"<!-{2}|-{2}>|<(/?)script(?=[ \t\n\r\f/>])",
                            re.I)
URL_MARK_RE = re.compile(
    r"&#[xX]0*([0-9A-Fa-f]{1,6});?|&#0*([0-9]{1,7});?"
    r"|&(amp|AMP|num|quest|equals|semi);|[?#&;=]")
NAMED_MARKS = {"amp": "&", "AMP": "&", "num": "#", "quest": "?",
               "equals": "=", "semi": ";"}
MOUNT_POINT = 0xA0000003
HIDDEN_SYSTEM = 0x2 | 0x4
TEMP_PREFIX = ".cache_bump_"
TEMP_SUFFIX = ".tmp"
TEMP_TRIES = 100
END_TAG_RES = {}


class TokenError(Exception):
    """The script cannot use the token."""


# ---------- URLs and queries ----------

def clean(value):
    """Drop the tabs and line breaks that a browser drops from a URL."""
    return value.replace("\t", "").replace("\n", "").replace("\r", "")


def is_local(url):
    """Say if a cleaned URL points at a file of the site itself."""
    if SCHEME_RE.match(url) or url.startswith("#"):
        return False
    return not (url[:1] in ("/", "\\") and url[1:2] in ("/", "\\"))


def url_marks(url):
    """Yield (start, end, mark) for each ?, #, &, ; and = of a URL.

    A page may write a mark as a character reference, such as &amp; or
    &#38;. Other references are text, so the # in them starts no fragment.
    """
    for m in URL_MARK_RE.finditer(url):
        hexa, digits, named = m.group(1), m.group(2), m.group(3)
        if hexa is not None or digits is not None:
            code = int(hexa, 16) if hexa is not None else int(digits)
            mark = chr(code) if code < 0x110000 else ""
        elif named:
            mark = NAMED_MARKS[named]
        else:
            mark = m.group(0)
        if mark and mark in "?#&;=":
            yield m.start(), m.end(), mark


def url_parts(url):
    """Split a URL as the page writes it.

    Return (path end, query start, params, fragment start). The query
    starts after the ? mark, and its start is -1 when the URL has no query.
    params is None when the URL has no query or an empty one. Else it lists
    each parameter as (name start, name end, value start, value end). The
    value start is None when the parameter has no = sign.
    """
    path_end = query_at = -1
    frag = len(url)
    cuts = []
    eqs = []
    for start, end, mark in url_marks(url):
        if mark == "#":
            frag = start
            break
        if query_at < 0:
            if mark == "?":
                path_end, query_at = start, end
        elif mark in "&;":
            cuts.append((start, end))
        elif mark == "=":
            eqs.append((start, end))
    if query_at < 0:
        return frag, -1, None, frag
    if not clean(url[query_at:frag]):
        return path_end, query_at, None, frag
    params = []
    begin = query_at
    k = 0
    for cut_start, cut_end in cuts + [(frag, frag)]:
        # The = signs come in page order, so k only moves forward.
        while k < len(eqs) and eqs[k][0] < begin:
            k += 1
        if k < len(eqs) and eqs[k][0] < cut_start:
            params.append((begin, eqs[k][0], eqs[k][1], cut_start))
        else:
            params.append((begin, cut_start, None, None))
        begin = cut_end
    return path_end, query_at, params, frag


class Ref(object):
    """One href or src value in a page, with its parts."""

    def __init__(self, start, end, url):
        self.start = start
        self.end = end
        self.url = url
        self.path_end, self.query, params, self.frag = url_parts(url)
        whole = clean(url)
        self.local = bool(whole) and is_local(whole)
        self.path = clean(url[:self.path_end]).lower()
        self.slots = None
        self.values = None
        if params is None:
            self.kind = "none"
        else:
            self.slots = [p for p in params if clean(url[p[0]:p[1]]) == "v"]
            if not self.slots:
                self.kind = "foreign"
            else:
                self.values = [clean(url[p[2]:p[3]]) if p[2] is not None
                               else "" for p in self.slots]
                self.kind = "token" if any(self.values) else "none"
        self.token = next((v for v in self.values or [] if v), None)

    def holds(self, token):
        """Say if every v value of this reference is the token."""
        return bool(self.values) and all(v == token for v in self.values)

    def stamped(self, token):
        """Return the URL with every v value set to the token.

        Only the token goes in. Every byte the URL had stays where it was.
        """
        url = self.url
        if self.kind == "foreign":
            return url
        if not self.slots:
            if self.query >= 0:
                # An empty query keeps its mark and the bytes after it.
                return url[:self.frag] + "v=" + token + url[self.frag:]
            return url[:self.path_end] + "?v=" + token + url[self.frag:]
        parts = []
        last = 0
        for name_start, name_end, value_start, value_end in self.slots:
            if value_start is None:
                parts.append(url[last:name_end] + "=" + token)
                last = name_end
            else:
                parts.append(url[last:value_start] + token)
                last = value_end
        parts.append(url[last:])
        return "".join(parts)


# ---------- reading HTML ----------

def end_tag_re(name):
    """Return a pattern for the end tag of an element."""
    if name not in END_TAG_RES:
        END_TAG_RES[name] = re.compile(
            "</" + name + "(?=[ \t\n\r\f/>])", re.I)
    return END_TAG_RES[name]


def skip_comment(text, i):
    """Return the index after the comment that starts at text[i]."""
    m = SHORT_COMMENT_RE.match(text, i)
    if m:
        return m.end()
    m = COMMENT_END_RE.search(text, i + 4)
    return len(text) if m is None else m.end()


def script_end(text, i):
    """Return where the end tag of the script body at text[i] starts, or -1.

    A browser reads a script body in three states. Plain: an end tag ends
    the body, and <!-- leads to escaped. Escaped: an end tag ends the body,
    the comment end leads back to plain, and a script start tag leads to
    double escaped. Double escaped: an end tag leads back to escaped, and
    the comment end leads back to plain.
    """
    state = 0
    pos = i
    while True:
        m = SCRIPT_MARK_RE.search(text, pos)
        if m is None:
            return -1
        mark = m.group(0)
        if mark.startswith("<!"):
            if state == 0:
                state = 1
            pos = m.start() + 2
        elif mark.startswith("-"):
            state = 0
            pos = m.end()
        elif m.group(1):
            if state < 2:
                return m.start()
            state = 1
            pos = m.end()
        else:
            if state == 1:
                state = 2
            pos = m.end()


def raw_end(text, name, i):
    """Return where the end tag of a raw text body at text[i] starts, or -1."""
    m = end_tag_re(name).search(text, i)
    return m.start() if m else -1


def read_value(text, q):
    """Read an attribute value at text[q]. Return (span, next index)."""
    n = len(text)
    if q < n and text[q] in "\"'":
        close = text.find(text[q], q + 1)
        if close < 0:
            return None, None
        return (q + 1, close), close + 1
    p = q
    while p < n and text[p] not in SPACE + ">":
        p += 1
    return (q, p), p


def read_tag(text, i):
    """Read the tag whose name starts at text[i + 1].

    Return (name, attrs, end, closed), or None when the tag never closes.
    attrs maps each attribute name to the span of its first value, or None.
    closed says the tag ends with />.
    """
    n = len(text)
    p = i + 1
    while p < n and text[p] not in SPACE + "/>":
        p += 1
    name = text[i + 1:p].lower()
    attrs = {}
    while True:
        closed = False
        while p < n and text[p] in SPACE + "/":
            closed = text[p] == "/"
            p += 1
        if p >= n:
            return None
        if text[p] == ">":
            return name, attrs, p + 1, closed
        start = p
        p += 1
        while p < n and text[p] not in SPACE + "/>=":
            p += 1
        attr = text[start:p].lower()
        q = p
        while q < n and text[q] in SPACE:
            q += 1
        span = None
        if q < n and text[q] == "=":
            q += 1
            while q < n and text[q] in SPACE:
                q += 1
            span, p = read_value(text, q)
            if span is None:
                return None
        attrs.setdefault(attr, span)


def attr_text(text, attrs, name):
    """Return the value of an attribute, or an empty string."""
    span = attrs.get(name)
    return text[span[0]:span[1]] if span else ""


def tag_refs(text, name, attrs):
    """Return the local references in one link or script tag."""
    rel = attr_text(text, attrs, "rel").lower()
    icon = name == "link" and any("icon" in w.split("-")
                                  for w in SPACES_RE.split(rel))
    found = []
    for attr in ("href", "src"):
        span = attrs.get(attr)
        if not span:
            continue
        start, end = span
        while start < end and text[start] <= " ":
            start += 1
        while end > start and text[end - 1] <= " ":
            end -= 1
        ref = Ref(start, end, text[start:end])
        if ref.local and (ref.path.endswith(ASSET_ENDS)
                          or (attr == "href" and icon)):
            found.append(ref)
    return found


class Soft(object):
    """An open pre, code or listing element, read as a code sample.

    It ends at its own end tag, or at the end tag of a block that holds it.
    Blocks opened inside it do not count. The references found in it count
    unless its own end tag closes it. A browser closes such an element in
    other ways too, so a tag after an unclosed one may load.
    """

    def __init__(self, name):
        self.name = name
        self.depth = 0
        self.opened = {}
        self.refs = []
        self.module = False
        # A p can hold a code element, but never a pre or a listing.
        self.blocks = BLOCK_TAGS if name == "code" else BLOCK_TAGS - {"p"}

    def start(self, name):
        """Note a start tag inside the element."""
        if name == self.name:
            self.depth += 1
        elif name in self.blocks:
            self.opened[name] = self.opened.get(name, 0) + 1

    def ends_at(self, name):
        """Note an end tag inside the element.

        Return "own" when its own end tag closes it, "block" when the end
        tag of a block that holds it ends it, or None.
        """
        if name == self.name:
            if not self.depth:
                return "own"
            self.depth -= 1
        elif name in self.blocks:
            if not self.opened.get(name):
                return "block"
            self.opened[name] -= 1
        return None


def opens_html(space, name, text, attrs):
    """Say if a start tag in svg or math opens a part that holds HTML."""
    if space == "svg":
        return name in SVG_POINTS
    if name == "annotation-xml":
        kind = attr_text(text, attrs, "encoding").strip(SPACE).lower()
        return kind in HTML_ENCODINGS
    return name in MATH_POINTS


def leaves_foreign(name, attrs):
    """Say if a start tag in svg or math ends the foreign content."""
    return name in LEAVE_FOREIGN or (
        name == "font" and any(a in attrs for a in FONT_ATTRS))


class Frames(object):
    """The open svg and math elements, and the parts in them that hold HTML.

    Each frame is ("foreign", name) or ("html", name). Foreign rules apply
    when the innermost frame is foreign. The count of open frames lets an
    end tag that closes no frame pass without a walk over the stack.
    """

    def __init__(self):
        self.stack = []
        self.count = {}

    def foreign(self):
        """Say if foreign rules apply."""
        return bool(self.stack) and self.stack[-1][0] == "foreign"

    def space(self):
        """Return the name of the innermost frame."""
        return self.stack[-1][1]

    def push(self, kind, name):
        """Open a frame."""
        self.stack.append((kind, name))
        self.count[(kind, name)] = self.count.get((kind, name), 0) + 1

    def drop(self, k):
        """Close the frames from index k on."""
        for frame in self.stack[k:]:
            self.count[frame] -= 1
        del self.stack[k:]

    def close(self, kind, name):
        """Close the innermost frame of this kind and name, and those in it."""
        if not self.count.get((kind, name)):
            return
        k = len(self.stack) - 1
        while self.stack[k] != (kind, name):
            k -= 1
        self.drop(k)

    def leave_foreign(self):
        """Close the svg and math frames down to the innermost HTML part."""
        k = len(self.stack)
        while k and self.stack[k - 1][0] == "foreign":
            k -= 1
        self.drop(k)


def scan(text):
    """Return (refs, module) for one page.

    refs holds every local reference in page order. module says if the page
    loads an ES module.
    """
    refs = []
    module = False
    soft = None
    frames = Frames()
    n = len(text)
    i = 0
    while True:
        i = text.find("<", i)
        if i < 0 or i + 1 >= n:
            break
        c = text[i + 1]
        foreign = frames.foreign()
        if text.startswith("<!--", i):
            i = skip_comment(text, i)
            continue
        if c == "/" and i + 2 < n and text[i + 2] in LETTERS:
            tag = read_tag(text, i + 1)
            if tag is None:
                break
            name, i = tag[0], tag[2]
            if name in FOREIGN_TAGS:
                frames.close("foreign", name)
            elif foreign and name in ("p", "br"):
                frames.leave_foreign()
            else:
                frames.close("html", name)
            how = soft.ends_at(name) if soft is not None else None
            if how:
                if how == "block":
                    refs.extend(soft.refs)
                    module = module or soft.module
                soft = None
            continue
        if foreign and text.startswith("<![CDATA[", i):
            close = text.find("]]>", i + 9)
            if close < 0:
                break
            i = close + 3
            continue
        if c in "!?/":
            close = text.find(">", i + 1)
            if close < 0:
                break
            i = close + 1
            continue
        if c not in LETTERS:
            i += 1
            continue
        tag = read_tag(text, i)
        if tag is None:
            break
        name, attrs, i, closed = tag
        if foreign and leaves_foreign(name, attrs):
            frames.leave_foreign()
            foreign = False
        if soft is not None:
            soft.start(name)
        if name in ("link", "script"):
            found = tag_refs(text, name, attrs)
            kind = attr_text(text, attrs, "type").strip(SPACE).lower()
            loads = name == "script" and kind == "module"
            if soft is not None:
                soft.refs.extend(found)
                soft.module = soft.module or loads
            else:
                refs.extend(found)
                module = module or loads
        if name in FOREIGN_TAGS:
            if not closed:
                frames.push("foreign", name)
            continue
        if foreign:
            if closed:
                continue
            if opens_html(frames.space(), name, text, attrs):
                frames.push("html", name)
                continue
        if name == "script":
            end = script_end(text, i)
        elif name == "plaintext":
            end = -1
        elif name in RAW_TAGS:
            end = raw_end(text, name, i)
        else:
            if name in SOFT_TAGS and soft is None:
                soft = Soft(name)
            continue
        if end < 0:
            break
        # Read the end tag here, so it closes no frame and no block.
        tag = read_tag(text, end + 1)
        if tag is None:
            break
        i = tag[2]
    if soft is not None:
        refs.extend(soft.refs)
        module = module or soft.module
    refs.sort(key=lambda r: r.start)
    return refs, module


# ---------- files ----------

def reason_of(exc):
    """Return a short reason for an OS error."""
    return exc.strerror or type(exc).__name__


def is_link(path):
    """Say if a path is a symbolic link or a Windows junction."""
    if os.path.islink(path):
        return True
    try:
        info = os.lstat(path)
    except OSError:
        return False
    return getattr(info, "st_reparse_tag", 0) == MOUNT_POINT


def read_page(path):
    """Return (text, None) for a page, or (None, reason) to skip it."""
    if is_link(path):
        return None, "the page is a link"
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        return None, "could not be read: " + reason_of(exc)
    if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return None, "UTF-32 byte order mark"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return None, "UTF-16 byte order mark"
    if b"\x00" in data:
        return None, "NUL byte"
    return data.decode("latin-1"), None


def write_problem(path):
    """Return why the script cannot write a page, or None.

    A bump and a dry run both ask this, so they report the same pages. On
    Windows os.access sees only the read-only bit. So the script also opens
    the page for writing there, writes nothing and closes it. That shows a
    right that forbids the write, or a program that holds the page open.
    """
    if not os.path.exists(path):
        return "could not be written: the page is gone"
    if not os.access(path, os.W_OK):
        return "could not be written: the page is read-only"
    if not os.access(os.path.dirname(path), os.W_OK):
        return "could not be written: its folder is read-only"
    if os.name == "nt":
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_APPEND
                             | getattr(os, "O_BINARY", 0)))
        except OSError as exc:
            return "could not be written: " + reason_of(exc)
    return None


def make_temp(folder):
    """Make a new temp file in a folder. Return (fd, path).

    The name is random. Only a name that exists already gets another try,
    at most TEMP_TRIES times. Any other error goes to the caller at once.
    On Windows tempfile.mkstemp tries again after every PermissionError, so
    a folder whose rights forbid new files would keep it busy for days.
    """
    flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL
             | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    for _ in range(TEMP_TRIES):
        path = os.path.join(folder, TEMP_PREFIX + os.urandom(6).hex()
                            + TEMP_SUFFIX)
        try:
            return os.open(path, flags, 0o600), path
        except FileExistsError:
            continue
    raise FileExistsError(errno.EEXIST, "no free temp file name")


def drop_temp(tmp):
    """Remove a temp file. Return a note for the reason when it stays."""
    try:
        os.remove(tmp)
    except FileNotFoundError:
        return ""
    except OSError:
        return ". Its temp file %s stays" % os.path.basename(tmp)
    return ""


def changed_on_disk(path, old_text):
    """Return a reason when the page differs from the first read, or None."""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except FileNotFoundError:
        return "could not be written: the page is gone"
    if data != old_text.encode("latin-1"):
        return "could not be written: the page changed during the run"
    return None


def keep_attributes(tmp, old):
    """Give the temp file the hidden and system bits of the page.

    This applies on Windows only. The replace gives the page a new file, so
    the page would lose these bits.
    """
    bits = getattr(old, "st_file_attributes", 0) & HIDDEN_SYSTEM
    if not bits:
        return
    import ctypes
    want = (os.stat(tmp).st_file_attributes | bits) & ~0x80
    if not ctypes.windll.kernel32.SetFileAttributesW(tmp, want):
        raise ctypes.WinError()


def write_page(path, text, old_text):
    """Write a page through a temp file in its own folder.

    Right before the replace the script reads the page again. When it
    differs from old_text, the page stays as it is. Return a reason when
    the write fails, or None. On any other exception, such as Ctrl+C, the
    temp file goes and the exception goes on.
    """
    try:
        old = os.stat(path)
        fd, tmp = make_temp(os.path.dirname(path))
    except FileNotFoundError:
        return "could not be written: the page is gone"
    except OSError as exc:
        return "could not be written: " + reason_of(exc)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode("latin-1"))
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, stat.S_IMODE(old.st_mode))
        keep_attributes(tmp, old)
        reason = changed_on_disk(path, old_text)
        if reason is None:
            os.replace(tmp, path)
            return None
    except OSError as exc:
        reason = "could not be written: " + reason_of(exc)
    except BaseException:
        drop_temp(tmp)
        raise
    return reason + drop_temp(tmp)


def to_rel(root, path):
    """Return a path relative to the root with forward slashes."""
    rel = os.path.relpath(path, root)
    return "." if rel == "." else rel.replace(os.sep, "/")


def read_excludes(root, values):
    """Sort the --exclude values into folder names and paths.

    Return (names, paths, problem). names and paths map a compare key to
    the value as given. problem is an error message, or None. The value as
    given decides between name and path.
    """
    names = {}
    paths = {}
    for value in values:
        flat = value.replace("\\", "/")
        drive = os.path.splitdrive(value)[0]
        if "/" not in flat and not drive:
            if flat in ("", ".", ".."):
                return None, None, "--exclude needs a folder: " + value
            names[os.path.normcase(flat)] = value
            continue
        if flat.startswith("/") or drive or os.path.isabs(flat):
            full = os.path.abspath(flat)
        else:
            full = os.path.abspath(os.path.join(root, flat))
        try:
            rel = to_rel(root, full)
        except ValueError:
            rel = ".."
        if rel == "." or rel == ".." or rel.startswith("../"):
            return None, None, ("--exclude is not a folder under the root: "
                                + value)
        if not os.path.isdir(full):
            return None, None, ("--exclude names no folder under the root: "
                                + value)
        paths[os.path.normcase(rel)] = value
    return names, paths, None


def is_temp(name):
    """Say if a file name has the form of this tool's temp files."""
    return name.startswith(TEMP_PREFIX) and name.endswith(TEMP_SUFFIX)


def find_pages(root, names, paths):
    """Walk the root.

    Return (pages, folder problems, unmatched values, temp files). A path
    value matches when the walk meets its folder in the same letter case,
    as the system compares names. So on macOS a path in another letter case
    matches nothing, and the run stops with an error.
    """
    matched_names = set()
    matched_paths = set()
    problems = []
    pages = []
    temps = []

    def on_error(exc):
        where = to_rel(root, exc.filename or root)
        problems.append((where + "/", "could not be read: " + reason_of(exc)))

    for folder, dirnames, filenames in os.walk(root, onerror=on_error):
        keep = []
        for d in dirnames:
            path = os.path.join(folder, d)
            name_key = os.path.normcase(d)
            path_key = os.path.normcase(to_rel(root, path))
            if name_key in names:
                matched_names.add(name_key)
            if path_key in paths:
                matched_paths.add(path_key)
            if (d.lower() in SKIP_DIRS or name_key in names
                    or path_key in paths or is_link(path)):
                continue
            keep.append(d)
        dirnames[:] = keep
        for f in filenames:
            if f.lower().endswith(PAGE_ENDS):
                pages.append(to_rel(root, os.path.join(folder, f)))
            elif is_temp(f):
                temps.append(to_rel(root, os.path.join(folder, f)))
    unmatched = ([names[k] for k in names if k not in matched_names]
                 + [paths[k] for k in paths if k not in matched_paths])
    return sorted(pages), problems, unmatched, sorted(temps)


class Page(object):
    """One page of the site as read from disk."""

    def __init__(self, root, rel):
        self.rel = rel
        self.path = os.path.join(root, *rel.split("/"))
        self.text, self.reason = read_page(self.path)
        self.write_error = None
        self.refs, self.module = ([], False)
        if self.text is not None:
            self.refs, self.module = scan(self.text)


# ---------- the token ----------

def suffix_rank(suffix):
    """Order suffixes as '', a to z, then aa to zz."""
    return len(suffix), suffix


def next_suffix(suffix):
    """Return the suffix after this one, or None after zz."""
    if suffix == "":
        return "a"
    if suffix == "z":
        return "aa"
    if len(suffix) == 1:
        return chr(ord(suffix) + 1)
    first, last = suffix
    if last != "z":
        return first + chr(ord(last) + 1)
    if first != "z":
        return chr(ord(first) + 1) + "a"
    return None


def is_date(digits):
    """Say if eight digits form a real calendar date."""
    try:
        datetime.strptime(digits, "%Y%m%d")
    except ValueError:
        return False
    return True


def choose_token(given, held, today):
    """Return (token, later date or None). Raise TokenError when none fits."""
    if given is not None:
        if given in held:
            raise TokenError("the site already holds the token %s. "
                             "Pick another one." % given)
        return given, None
    dated = {}
    for token in held:
        m = DATE_TOKEN_RE.fullmatch(token)
        if m and is_date(m.group(1)):
            dated.setdefault(m.group(1), []).append(m.group(2))
    base = max([today] + list(dated))
    later = base if base != today else None
    if base not in dated:
        return base, later
    suffix = next_suffix(max(dated[base], key=suffix_rank))
    if suffix is None:
        raise TokenError("no suffix left for %s. Pass --token." % base)
    return base + suffix, later


# ---------- report ----------

def shown(value, url=False):
    """Return a value as plain ASCII on one line for the report."""
    if url:
        value = value.encode("latin-1").decode("utf-8", "replace")
    return "".join(c if " " <= c <= "~" else
                   c.encode("unicode_escape").decode("ascii") for c in value)


def plural(count, word):
    """Return a count with its word in the right number."""
    return "%d %s%s" % (count, word, "" if count == 1 else "s")


def notes(pages, problems, temps):
    """Return the foreign, skipped and note lines shared by every mode."""
    lines = []
    for page in pages:
        for ref in page.refs:
            if ref.kind == "foreign":
                lines.append("foreign query: %s: %s"
                             % (shown(page.rel), shown(ref.url, True)))
    for where, reason in problems:
        lines.append("skipped: %s: %s" % (shown(where), shown(reason)))
    for page in pages:
        reason = page.reason or page.write_error
        if reason:
            lines.append("skipped: %s: %s" % (shown(page.rel), shown(reason)))
    for page in pages:
        if page.module:
            lines.append("note: %s loads an ES module. This tool does not "
                         "version the imports inside JS and CSS files."
                         % shown(page.rel))
    for rel in temps:
        lines.append("note: %s is a temp file of this tool. Delete it before "
                     "the upload." % shown(rel))
    return lines


def emit(lines):
    """Print report lines to stdout."""
    for line in lines:
        sys.stdout.write(line + "\n")
    sys.stdout.flush()


def fail(message):
    """Print an error to stderr and return exit code 2."""
    sys.stderr.write("error: " + shown(message) + "\n")
    return 2


def takers(pages):
    """Return (page, ref) for every reference that can take a token."""
    return [(p, r) for p in pages for r in p.refs if r.kind != "foreign"]


def count_skipped(pages, problems):
    """Return the number of skipped pages and folders."""
    return len(problems) + sum(1 for p in pages if p.reason or p.write_error)


def tie_rank(token):
    """Rank a token for a tie. The larger rank wins.

    Tokens compare as text, but in a date token the length of the suffix
    comes before the suffix, so 20261125aa ranks above 20261125z.
    """
    m = DATE_TOKEN_RE.fullmatch(token)
    if m and is_date(m.group(1)):
        return m.group(1) + str(len(m.group(2))) + m.group(2), token
    return token, token


def run_check(pages, problems, temps):
    """List the tokens of the site and say uniform or DRIFT.

    A check that skipped a page or a folder ends with DRIFT, also when the
    pages it read hold no reference.
    """
    lines = ["mode: check", "pages: %d" % len(pages)]
    skipped = count_skipped(pages, problems)
    refs = takers(pages)
    if not refs and not skipped:
        emit(lines + notes(pages, problems, temps) + ["nothing to bump"])
        return 1
    counts = {}
    for _, ref in refs:
        if ref.kind == "token":
            counts[ref.token] = counts.get(ref.token, 0) + 1
    # Most refs first. On a tie the larger token comes first, so a newer
    # date and a later suffix win. The first token line is the main token.
    order = sorted(counts, key=lambda t: (counts[t], tie_rank(t)),
                   reverse=True)
    main = order[0] if order else None
    for token in order:
        lines.append("token %s: %s" % (shown(token),
                                       plural(counts[token], "ref")))
    for page, ref in refs:
        if ref.kind == "token" and not ref.holds(main):
            lines.append("other token: %s: %s"
                         % (shown(page.rel), shown(ref.url, True)))
    missing = 0
    for page, ref in refs:
        if ref.kind == "none":
            missing += 1
            lines.append("no token: %s: %s"
                         % (shown(page.rel), shown(ref.url, True)))
    foreign = sum(1 for p in pages for r in p.refs if r.kind == "foreign")
    uniform = (not skipped and len(counts) == 1 and missing == 0
               and all(r.holds(main) for _, r in refs))
    lines += notes(pages, problems, temps)
    lines.append("refs: %d, tokens: %d, no token: %d, foreign queries: %d, "
                 "skipped: %d" % (len(refs), len(counts), missing, foreign,
                                  skipped))
    lines.append("uniform" if uniform else "DRIFT")
    emit(lines)
    return 2 if skipped else (0 if uniform else 1)


def plan_page(page, token):
    """Return (new text, count) with every reference on the token."""
    parts = []
    last = 0
    count = 0
    for ref in page.refs:
        if ref.kind == "foreign" or ref.holds(token):
            continue
        parts.append(page.text[last:ref.start])
        parts.append(ref.stamped(token))
        last = ref.end
        count += 1
    parts.append(page.text[last:])
    return "".join(parts), count


def find_stragglers(pages, token, planned):
    """Read the pages again and return every reference off the token.

    A bump reads the pages from disk. A dry run reads the planned texts.
    """
    found = []
    for page in pages:
        if page.reason:
            continue
        if planned is not None:
            text = planned[page.rel]
        else:
            text, reason = read_page(page.path)
            if text is None:
                found.append("%s: %s" % (shown(page.rel), shown(reason)))
                continue
        for ref in scan(text)[0]:
            if ref.kind != "foreign" and not ref.holds(token):
                found.append("%s: %s" % (shown(page.rel),
                                         shown(ref.url, True)))
    return found


def run_bump(pages, problems, temps, args):
    """Put the token on every reference, or show what that would change."""
    dry = args.dry_run
    first = "mode: dry run, no page is written" if dry else "mode: bump"
    lines = [first, "pages: %d" % len(pages)]
    refs = takers(pages)
    if not refs:
        if count_skipped(pages, problems):
            emit(lines + notes(pages, problems, temps)
                 + ["nothing to bump in the pages read"])
            return 2
        emit(lines + notes(pages, problems, temps) + ["nothing to bump"])
        return 1
    held = {v for p in pages for r in p.refs for v in r.values or [] if v}
    today = date.today().strftime("%Y%m%d")
    try:
        token, later = choose_token(args.token, held, today)
    except TokenError as exc:
        return fail(str(exc))
    lines.append("token: %s" % token)
    if later:
        lines.append("note: the site holds a later date than today: %s. "
                     "The new token goes on from it." % later)
    planned = {}
    changed = stamped = 0
    for page in pages:
        if page.reason:
            continue
        planned[page.rel] = page.text
        new_text, count = plan_page(page, token)
        if new_text == page.text:
            continue
        reason = write_problem(page.path)
        if reason is None and not dry:
            reason = write_page(page.path, new_text, page.text)
        if reason:
            page.write_error = reason
            continue
        planned[page.rel] = new_text
        changed += 1
        stamped += count
        lines.append("%s: %s stamped" % (shown(page.rel),
                                         plural(count, "ref")))
    stragglers = find_stragglers(pages, token, planned if dry else None)
    foreign = sum(1 for p in pages for r in p.refs if r.kind == "foreign")
    skipped = count_skipped(pages, problems)
    lines += notes(pages, problems, temps)
    lines.append("pages changed: %d, refs stamped: %d, foreign queries: %d, "
                 "skipped: %d" % (changed, stamped, foreign, skipped))
    lines.append("stragglers: %d" % len(stragglers))
    lines += ["straggler: " + s for s in stragglers]
    emit(lines)
    return 2 if skipped or stragglers else 0


def parse_args(argv):
    """Read the options."""
    ap = argparse.ArgumentParser(
        prog="cache_bump.py",
        description="Put one fresh ?v= token on the local CSS, JS and "
                    "favicon references of a static HTML site.")
    ap.add_argument("--root", required=True, metavar="SITE",
                    help="the folder of the site")
    ap.add_argument("--token", help="the token to use instead of the date")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true",
                      help="do a bump but write nothing")
    mode.add_argument("--check", action="store_true",
                      help="write nothing, list the tokens, end with "
                           "uniform or DRIFT")
    ap.add_argument("--exclude", action="append", default=[],
                    metavar="FOLDER",
                    help="a folder name, or a path from the root, to leave "
                         "out; give it once per folder")
    ap.add_argument("--version", action="version",
                    version="%(prog)s " + VERSION)
    args = ap.parse_args(argv)
    if args.check and args.token is not None:
        ap.error("--check takes no --token")
    return args


def main(argv=None):
    """Run the tool and return its exit code."""
    args = parse_args(argv)
    if not os.path.isdir(args.root):
        return fail("the root is not a folder: " + args.root)
    if args.token is not None and not TOKEN_ARG_RE.fullmatch(args.token):
        return fail("--token takes 1 to 32 letters, digits, dots, dashes "
                    "or underscores.")
    root = os.path.abspath(args.root)
    names, paths, problem = read_excludes(root, args.exclude)
    if problem:
        return fail(problem)
    rels, problems, unmatched, temps = find_pages(root, names, paths)
    if unmatched:
        return fail("--exclude matched no folder: " + ", ".join(unmatched))
    pages = [Page(root, rel) for rel in rels]
    if args.check:
        return run_check(pages, problems, temps)
    return run_bump(pages, problems, temps, args)


if __name__ == "__main__":
    sys.exit(main())
