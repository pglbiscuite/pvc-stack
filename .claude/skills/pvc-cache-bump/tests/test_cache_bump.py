"""Tests for cache_bump.py. Standard library only.

Run from the folder of the tool:
  python3 -B tests/test_cache_bump.py
Set CACHE_BUMP_SCRIPT to the path of another copy of the script to test it.
Each test makes its own temp folder. Most tests run the script on it in a
new process. A test that has to break a step loads the script as a module,
patches it and calls main.
"""
import ast
import contextlib
import importlib.util
import io
import os
import posixpath
import re
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from unittest import mock

# Loading the script must not leave a __pycache__ folder next to it.
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.environ.get("CACHE_BUMP_SCRIPT") or os.path.join(
    HERE, "..", "scripts", "cache_bump.py"))
CSS = b'<link rel="stylesheet" href="css/a.css">'
WIDE_CSS = '<link rel="stylesheet" href="b.css?v=20200101">'
HEAD = b'<link rel="stylesheet" href="css/a.css?v=r1">\n'
LATE = b'<script src="js/w.js?v=20200101"></script>'


def tok(data, old, new):
    """Return page bytes with one value changed."""
    return data.replace(old, new)


def stamped(data, names, token):
    """Return page bytes with ?v=token after each name."""
    for name in names:
        data = data.replace(name, name + b"?v=" + token)
    return data


def is_root():
    """Say if the tests run as root, who can write a read-only file."""
    return hasattr(os, "geteuid") and os.geteuid() == 0


class Base(unittest.TestCase):
    """A site folder of its own for every test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cb_test_")
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "site")
        os.mkdir(self.root)
        self.day = date.today()
        self.TODAY = self.day.strftime("%Y%m%d")
        self.T = self.TODAY.encode("ascii")

    def same_day(self):
        """Skip the test when the date changed while it ran."""
        if date.today() != self.day:
            self.skipTest("the date changed while the test ran")

    def put(self, rel, data):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(data, str):
            data = data.encode("ascii")
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def get(self, rel):
        with open(os.path.join(self.root, *rel.split("/")), "rb") as fh:
            return fh.read()

    def files(self):
        found = []
        for folder, _, names in os.walk(self.tmp.name):
            found += [os.path.join(folder, n) for n in names]
        return sorted(found)

    def run_tool(self, *args, **kw):
        cmd = [sys.executable, "-B", SCRIPT]
        if kw.get("root", True):
            cmd += ["--root", self.root]
        cmd += list(args)
        proc = subprocess.run(cmd, cwd=kw.get("cwd", self.tmp.name),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=120)
        self.same_day()
        out = proc.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        err = proc.stderr.decode("utf-8", "replace").replace("\r\n", "\n")
        return proc.returncode, out, err

    def last_line(self, out):
        lines = out.strip().splitlines()
        return lines[-1] if lines else ""

    def tool(self):
        """Load the script as a module, for a test that patches it."""
        spec = importlib.util.spec_from_file_location("cache_bump_under_test",
                                                      SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def run_inside(self, mod, *args):
        """Call main of a loaded script. Return (code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mod.main(["--root", self.root] + list(args))
        self.same_day()
        return code, out.getvalue(), err.getvalue()


class TestD1Bytes(Base):
    """D1: pages come back byte for byte except for the tokens."""

    def test_defect_cp1252_page_comes_back_byte_for_byte(self):
        page = b"<html><p>caf\xe9 cr\xe8me \x93q\x94</p>" + CSS + b"</html>"
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"css/a.css", b"css/a.css?v=" + self.T))

    def test_defect_crlf_line_ends_and_utf8_bom_stay(self):
        page = b"\xef\xbb\xbf<html>\r\n" + CSS + b"\r\n<p>\xc3\xa9</p>\n</html>\r\n"
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"css/a.css", b"css/a.css?v=" + self.T))

    def test_d1_utf16_page_is_skipped_and_run_ends_with_2(self):
        wide = WIDE_CSS.encode("utf-16")
        self.put("a.html", wide)
        self.put("b.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("a.html"), wide)
        self.assertIn("skipped: a.html: UTF-16 byte order mark", out)
        self.assertIn(b"css/a.css?v=" + self.T, self.get("b.html"))
        self.assertIn("b.html: 1 ref stamped", out)

    def test_d1_utf32_and_nul_pages_are_skipped(self):
        wide = WIDE_CSS.encode("utf-32")
        nul = CSS + b"\x00"
        self.put("a.html", wide)
        self.put("b.html", nul)
        self.put("z.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("a.html"), wide)
        self.assertEqual(self.get("b.html"), nul)
        self.assertIn("skipped: a.html: UTF-32 byte order mark", out)
        self.assertIn("skipped: b.html: NUL byte", out)
        self.assertIn(b"css/a.css?v=" + self.T, self.get("z.html"))

    def test_d1_unchanged_page_is_not_written_and_no_temp_file_stays(self):
        self.put("a.html", CSS)
        path = self.put("b.html", b"<p>no refs here</p>")
        os.utime(path, (1000000000, 1000000000))
        before = self.files()
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(os.stat(path).st_mtime, 1000000000)
        self.assertEqual(self.files(), before)

    def test_d1_failed_replace_keeps_the_page_whole(self):
        mod = self.tool()
        self.put("index.html", CSS)
        dirs = []
        real_make_temp = mod.make_temp

        def make_temp(folder):
            dirs.append(folder)
            return real_make_temp(folder)

        def no_space(src, dst):
            raise OSError(28, "No space left on device")

        with mock.patch.object(mod, "make_temp", make_temp):
            with mock.patch.object(mod.os, "replace", no_space):
                code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("index.html"), CSS)
        self.assertEqual(os.listdir(self.root), ["index.html"])
        self.assertEqual([os.path.normcase(d) for d in dirs],
                         [os.path.normcase(self.root)])
        self.assertIn("skipped: index.html: could not be written: "
                      "No space left on device", out)
        self.assertIn("stragglers: 1", out)

    @unittest.skipUnless(os.name == "nt", "Windows file attributes only")
    def test_d1_hidden_and_system_bits_stay(self):
        import ctypes
        k32 = ctypes.windll.kernel32
        hidden = self.put("h.html", CSS)
        system = self.put("s.html", CSS)
        k32.SetFileAttributesW(hidden, 0x2)
        k32.SetFileAttributesW(system, 0x4)
        self.addCleanup(k32.SetFileAttributesW, hidden, 0x80)
        self.addCleanup(k32.SetFileAttributesW, system, 0x80)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertTrue(os.stat(hidden).st_file_attributes & 0x2)
        self.assertTrue(os.stat(system).st_file_attributes & 0x4)
        for rel in ("h.html", "s.html"):
            self.assertEqual(self.get(rel),
                             tok(CSS, b"css/a.css", b"css/a.css?v=" + self.T))

    @unittest.skipIf(os.name == "nt", "POSIX mode bits only")
    def test_d1_mode_bits_stay(self):
        path = self.put("index.html", CSS)
        os.chmod(path, 0o640)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o640)
        self.assertIn(b"?v=" + self.T, self.get("index.html"))


class TestD2Pages(Base):
    """D2: which files are pages and which folders the script reads."""

    def test_defect_htm_and_upper_case_pages(self):
        self.put("about.htm", CSS)
        self.put("INDEX.HTML", CSS)
        self.put("notes.txt", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn(b"?v=" + self.T, self.get("about.htm"))
        self.assertIn(b"?v=" + self.T, self.get("INDEX.HTML"))
        self.assertEqual(self.get("notes.txt"), CSS)

    def test_defect_venv_and_other_tool_folders_are_not_read(self):
        skip = [".git", ".claude", "node_modules", ".vscode", "__pycache__",
                ".venv", "venv", "htmlcov", "lib/site-packages"]
        for folder in skip:
            self.put(folder + "/p.html", CSS)
        self.put("index.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        for folder in skip:
            self.assertEqual(self.get(folder + "/p.html"), CSS, folder)

    def test_d2_skip_list_ignores_letter_case(self):
        skip = ["a/.Git", "b/NODE_MODULES", "c/HTMLCOV", "d/Site-Packages",
                "e/.VENV"]
        for folder in skip:
            self.put(folder + "/p.html", CSS)
        self.put("f/.venv2/p.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        for folder in skip:
            self.assertEqual(self.get(folder + "/p.html"), CSS, folder)
        self.assertIn(b"?v=" + self.T, self.get("f/.venv2/p.html"))

    def test_d2_exclude_by_name_and_by_path(self):
        for rel in ("dist/p.html", "sub/dist/p.html", "docs/old/p.html",
                    "docs/new/p.html", "old/p.html"):
            self.put(rel, CSS)
        code, out, _ = self.run_tool("--exclude", "dist", "--exclude",
                                     "docs/old")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("dist/p.html"), CSS)
        self.assertEqual(self.get("sub/dist/p.html"), CSS)
        self.assertEqual(self.get("docs/old/p.html"), CSS)
        self.assertIn(b"?v=" + self.T, self.get("docs/new/p.html"))
        self.assertIn(b"?v=" + self.T, self.get("old/p.html"))

    def test_d2_exclude_value_with_a_slash_is_a_path(self):
        for value in ("./old", "old/", ".\\old"):
            for rel in ("old/p.html", "docs/old/p.html"):
                self.put(rel, CSS)
            code, out, _ = self.run_tool("--exclude", value)
            self.assertEqual(code, 0, (value, out))
            self.assertEqual(self.get("old/p.html"), CSS, value)
            self.assertIn(b"?v=" + self.T, self.get("docs/old/p.html"), value)

    def test_d2_absolute_exclude_inside_the_root(self):
        full = os.path.join(self.root, "old")
        for value in (full, full.replace("\\", "/")):
            for rel in ("index.html", "old/p.html", "docs/old/p.html"):
                self.put(rel, CSS)
            code, out, _ = self.run_tool("--exclude", value)
            self.assertEqual(code, 0, (value, out))
            self.assertEqual(self.get("old/p.html"), CSS, value)
            self.assertIn(b"?v=" + self.T, self.get("docs/old/p.html"), value)
            self.assertNotIn(self.tmp.name, out)

    def test_d2_wrong_exclude_is_refused_before_any_write(self):
        self.put("index.html", CSS)
        self.put("dist/p.html", CSS)
        outside = os.path.join(self.tmp.name, "outside")
        os.mkdir(outside)
        wrong = ["dsit", "docs/old", "index.html", outside, self.root, "",
                 ".", "./", "../site/dist/.."]
        before = self.files()
        for value in wrong:
            for mode in ([], ["--dry-run"], ["--check"]):
                code, out, err = self.run_tool("--exclude", value, *mode)
                self.assertEqual(code, 2, (value, mode, out, err))
                self.assertEqual(out, "", (value, mode))
                self.assertTrue(err.startswith("error: --exclude"),
                                (value, err))
        self.assertEqual(self.files(), before)
        self.assertEqual(self.get("index.html"), CSS)

    def test_d2_linked_folder_is_not_followed(self):
        outside = os.path.join(self.tmp.name, "outside")
        os.mkdir(outside)
        with open(os.path.join(outside, "p.html"), "wb") as fh:
            fh.write(CSS)
        link = os.path.join(self.root, "linked")
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            try:
                import _winapi
                _winapi.CreateJunction(outside, link)
            except Exception:
                self.skipTest("no right to make a folder link here")
        self.put("index.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        with open(os.path.join(outside, "p.html"), "rb") as fh:
            self.assertEqual(fh.read(), CSS)

    def test_d2_page_that_is_a_link_is_skipped(self):
        target = os.path.join(self.tmp.name, "target.html")
        with open(target, "wb") as fh:
            fh.write(CSS)
        try:
            os.symlink(target, os.path.join(self.root, "linked.html"))
        except (OSError, NotImplementedError, AttributeError):
            self.skipTest("no right to make a file link here")
        self.put("index.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: linked.html: the page is a link", out)
        with open(target, "rb") as fh:
            self.assertEqual(fh.read(), CSS)

    def test_d2_page_that_is_a_link_is_skipped_inside(self):
        mod = self.tool()
        self.put("index.html", CSS)
        self.put("linked.html", CSS)
        real = mod.is_link

        def is_link(path):
            return os.path.basename(path) == "linked.html" or real(path)

        with mock.patch.object(mod, "is_link", is_link):
            code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: linked.html: the page is a link", out)
        self.assertEqual(self.get("linked.html"), CSS)
        self.assertIn(b"?v=" + self.T, self.get("index.html"))


class TestD3Refs(Base):
    """D3: what counts as a reference."""

    def test_defect_bare_and_single_quoted_values(self):
        page = (b"<link rel=stylesheet href=css/a.css>"
                b"<script src='js/b.js'></script>"
                b'<script src="js/c.mjs"></script>')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"css/a.css", b"js/b.js",
                                        b"js/c.mjs"), self.T))

    def test_defect_img_token_is_not_read_by_check(self):
        page = (b'<link rel="stylesheet" href="css/a.css?v=' + self.T + b'">'
                b'<img src="p.png?v=20200101"><img src="i.js">'
                b'<a href="x.css">x</a>')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.last_line(out), "uniform")
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"a.css?v=" + self.T, b"a.css?v=r2"))

    def test_defect_data_src_and_data_href_are_not_refs(self):
        page = (b'<div data-src="lazy.js"></div>'
                b'<script data-src="x.js"></script>'
                b'<link rel="stylesheet" data-href="y.css">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.get("index.html"), page)

    def test_defect_code_sample_in_pre_and_other_text(self):
        page = (CSS + b'<pre>&lt;link href="demo.css"&gt;\n'
                b'<link rel="stylesheet" href="demo2.css"></pre>'
                b'<code><script src="c.js"></script></code>'
                b'<textarea><link rel="stylesheet" href="t.css"></textarea>'
                b'<!-- <link rel="stylesheet" href="old.css"> -->'
                b'<style>/* <link rel="stylesheet" href="s.css"> */</style>'
                b'<title><script src="t.js"></script></title>')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"css/a.css", b"css/a.css?v=" + self.T))

    def test_defect_inline_script_body_is_not_read(self):
        page = (b'<script>var s = document.createElement("script");'
                b's.src = "x.js"; document.write(\'<script src="y.js">'
                b'<\\/script>\');</script>' + CSS)
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"css/a.css", b"css/a.css?v=" + self.T))

    def test_d3_escaped_script_body_runs_to_its_real_end(self):
        legacy = (b'<script type="text/javascript">\n<!--\n'
                  b"document.write('<script src=\"ads.js\"></script>');\n"
                  b"document.write('<link rel=\"stylesheet\" href=\"ads.css\">');"
                  b"\n//-->\n</script>\n<link rel=stylesheet href=real.css>\n"
                  b'<script>var s = "<!--";</script>'
                  b"<link rel=stylesheet href=after.css>\n"
                  b'<script>var t = "<!--<script>";</script>'
                  b"<link rel=stylesheet href=inside.css></script>"
                  b"<link rel=stylesheet href=last.css>\n")
        self.put("index.html", legacy)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(legacy, (b"real.css", b"after.css",
                                          b"last.css"), self.T))

    def test_d3_escaped_script_does_not_hide_a_real_ref(self):
        page = (b'<link rel="stylesheet" href="a.css?v=r1">\n<script>\n<!--\n'
                b"document.write('<script src=\"x.js\"></script>');\n"
                b"var s = \"<b title='x\";\n//-->\n</script>\n"
                b'<link rel="stylesheet" href="real.css?v=20200101">\n'
                b"<p title='y'>t</p>\n")
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (1, "DRIFT"), out)
        self.assertIn("other token: index.html: real.css?v=20200101", out)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         page.replace(b"?v=r1", b"?v=r2")
                         .replace(b"?v=20200101", b"?v=r2"))

    def test_d3_unclosed_code_ends_at_the_block_that_holds_it(self):
        page = (b'<link rel="stylesheet" href="a.css?v=r1">\n'
                b"<p>Run <code>npm install</p>\n"
                b'<link rel="stylesheet" href="late.css?v=20200101">\n'
                b'<script src="late.js?v=20200101"></script>\n'
                b"<p>Then <code>npm start</code>.</p>\n")
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (1, "DRIFT"), out)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertIn("index.html: 3 refs stamped", out)
        self.assertEqual(self.get("index.html"),
                         page.replace(b"?v=r1", b"?v=r2")
                         .replace(b"?v=20200101", b"?v=r2"))

    def test_d3_where_pre_and_code_end(self):
        # Only a pre or code that its own end tag closes holds no refs.
        page = (b'<pre><div>x</div><link rel="stylesheet" href="in1.css"></pre>'
                b'<div><pre><link rel="stylesheet" href="end2.css"></div>'
                b'<link rel="stylesheet" href="out1.css">'
                b'<pre>x</p><link rel="stylesheet" href="in3.css"></pre>'
                b'<ul><li><code>a<link rel="stylesheet" href="end4.css"></li>'
                b'</ul><link rel="stylesheet" href="out2.css">'
                b'<pre>sample<link rel="stylesheet" href="open.css">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"end2.css", b"out1.css", b"end4.css",
                                        b"out2.css", b"open.css"), self.T))

    def test_d3_unclosed_script_hides_the_rest(self):
        page = CSS + b'<script>var a = 1;\n<link rel="stylesheet" href="in.css">\n'
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"css/a.css", b"css/a.css?v=" + self.T))

    def test_d3_self_closed_raw_tags_still_have_a_body_in_html(self):
        page = (b"<textarea/><link rel=stylesheet href=ta.css></textarea>\n"
                b"<title/><link rel=stylesheet href=ti.css></title>\n"
                b'<script src="a.js"/><link rel=stylesheet href=sc.css>'
                b"</script>\n"
                b'<svg><script href="s.js"/></svg>'
                b"<link rel=stylesheet href=after.css>\n"
                b'<svg><p>x</p><script src="b.js"/>'
                b"<link rel=stylesheet href=in.css></script>\n"
                b"<link rel=stylesheet href=real.css>\n")
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"a.js", b"s.js", b"after.css",
                                        b"b.js", b"real.css"), self.T))

    def test_d3_mjs_and_icons_of_any_type(self):
        page = (b'<link rel="icon" href="favicon.ico">'
                b'<link rel="apple-touch-icon" href="t.png">'
                b'<link rel="SHORTCUT ICON" href="f2.png">'
                b'<link rel="iconic" href="no.png">'
                b'<link rel="preload" href="font.woff2">'
                b'<script type="module" src="app.mjs"></script>'
                b'<svg><script href="s.js"/></svg>'
                b'<link rel="stylesheet" href="after.css">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        want = page
        for name in (b"favicon.ico", b"t.png", b"f2.png", b"app.mjs",
                     b"s.js", b"after.css"):
            want = tok(want, b'"' + name + b'"',
                       b'"' + name + b"?v=" + self.T + b'"')
        self.assertEqual(self.get("index.html"), want)

    def test_d3_letter_case_of_tags_attributes_and_file_types(self):
        page = (b'<link rel="stylesheet" href="css/A.CSS">'
                b'<script src="JS/B.JS"></script>'
                b'<script type="module" src="C.MJS"></script>'
                b'<LINK REL="stylesheet" HREF="d.css">'
                b'<SCRIPT SRC="e.js"></SCRIPT>'
                b'<Link Rel="Shortcut Icon" Href="FAV.ICO">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("index.html: 6 refs stamped", out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"A.CSS", b"B.JS", b"C.MJS", b"d.css",
                                        b"e.js", b"FAV.ICO"), self.T))

    def test_d3_rel_splits_on_html_spaces_only(self):
        page = (b'<link rel="shortcut\xa0icon" href="nbsp.png">'
                b'<link rel="shortcut\x0bicon" href="vt.png">'
                b'<link rel="shortcut\ticon" href="tab.png">'
                b'<link rel="stylesheet" href="a.css">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"tab.png", b"a.css"), self.T))


class TestD4Local(Base):
    """D4: only local values are references."""

    def test_d4_remote_values_are_left_alone_and_not_counted(self):
        page = (b'<link rel="stylesheet" href="css/a.css?v=' + self.T + b'">'
                b'<script src="https://cdn.x/a.js?v=1"></script>'
                b'<script src="HTTP://cdn.x/b.js"></script>'
                b'<link rel="stylesheet" href="//cdn.x/c.css?v=2">'
                b'<link rel="icon" href="data:image/png;base64,AAAA">'
                b'<link rel="icon" href="#">'
                b'<link rel="icon" href="#icon.png">'
                b'<script src=" https://cdn.example/x.js"></script>'
                b'<script src="blob:abc.js"></script>')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("refs: 1,", out)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         tok(page, b"a.css?v=" + self.T, b"a.css?v=r2"))

    def test_d4_values_a_browser_reads_as_remote(self):
        page = (b'<script src="\\\\cdn.example.com/a.js"></script>'
                b'<script src="/\\cdn.example.com/b.js"></script>'
                b'<script src="\\/cdn.example.com/c.js"></script>'
                b'<script src="h\ttps://cdn.example.com/e.js"></script>'
                b'<link rel="stylesheet" href="b.css\n?v=20200101">'
                b'<link rel="stylesheet" href="local.css">')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         page.replace(b"b.css\n?v=20200101", b"b.css\n?v=r2")
                         .replace(b'"local.css"', b'"local.css?v=r2"'))


class TestD5Query(Base):
    """D5: only the v value changes."""

    def test_defect_lost_lang_parameter_and_fragment(self):
        page = (b'<link rel="stylesheet" href="a.css?v=1&lang=en">'
                b'<link rel="stylesheet" href="b.css?lang=en&v=1#x">'
                b'<link rel="stylesheet" href="c.css?v=1&amp;lang=en">'
                b'<link rel="stylesheet" href="d.css#top">'
                b'<link rel="stylesheet" href="e.css?lang=en&amp;v=1">'
                b'<link rel="stylesheet" href="f.css?ver=2">'
                b'<link rel="stylesheet" href="g.css?vendor=x&v=1">')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        got = self.get("index.html")
        t = self.T
        self.assertIn(b'"a.css?v=' + t + b'&lang=en"', got)
        self.assertIn(b'"b.css?lang=en&v=' + t + b'#x"', got)
        self.assertIn(b'"c.css?v=' + t + b'&amp;lang=en"', got)
        self.assertIn(b'"d.css?v=' + t + b'#top"', got)
        self.assertIn(b'"e.css?lang=en&amp;v=' + t + b'"', got)
        self.assertIn(b'"f.css?ver=2"', got)
        self.assertIn(b'"g.css?vendor=x&v=' + t + b'"', got)
        self.assertIn("foreign query: index.html: f.css?ver=2", out)

    def test_d5_foreign_query_is_left_listed_once_and_no_drift(self):
        page = CSS + b'<link rel="stylesheet" href="e.css?lang=en">'
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("e.css?lang=en"), 1, out)
        self.assertIn(b'"e.css?lang=en"', self.get("index.html"))
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.last_line(out), "uniform")

    def test_d5_ampersand_written_as_a_reference(self):
        forms = [b"&#38;", b"&#038;", b"&#x26;", b"&#X0026;", b"&AMP;"]
        page = b"".join(b'<link rel="stylesheet" href="r%d.css?lang=en%sv=1">'
                        % (n, form) for n, form in enumerate(forms))
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         page.replace(b"v=1", b"v=r2"))
        self.assertNotIn("foreign query:", out)
        self.put("index.html", b'<link rel="stylesheet" href="a.css?v=r2">'
                 b'<link rel="stylesheet" href="b.css?lang=en&#038;v=20200101">')
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (1, "DRIFT"), out)

    def test_d5_semicolon_splits_parameters(self):
        page = b'<link rel="stylesheet" href="q.css?v=1;lang=en">'
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         page.replace(b"v=1;", b"v=r2;"))

    def test_d5_every_v_value_changes(self):
        page = (b'<link rel="stylesheet" href="m.css?v=1&v=2">'
                b'<link rel="stylesheet" href="g.css?v">'
                b'<link rel="stylesheet" href="h.css?v=&lang=en">'
                b'<link rel="stylesheet" href="k.css?">')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         b'<link rel="stylesheet" href="m.css?v=r2&v=r2">'
                         b'<link rel="stylesheet" href="g.css?v=r2">'
                         b'<link rel="stylesheet" href="h.css?v=r2&lang=en">'
                         b'<link rel="stylesheet" href="k.css?v=r2">')


class TestD6Token(Base):
    """D6: how the script picks the token and which tokens it refuses."""

    def test_d6_default_token_is_today(self):
        self.put("index.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("token: " + self.TODAY + "\n", out)

    def test_defect_second_run_on_its_own_output(self):
        foreign = b'<link rel="stylesheet" href="e.css?lang=en">'
        self.put("index.html", CSS + foreign)
        for want in (self.TODAY, self.TODAY + "a", self.TODAY + "b"):
            code, out, _ = self.run_tool()
            self.assertEqual(code, 0, out)
            self.assertIn("token: " + want + "\n", out)
            code, out, _ = self.run_tool("--check")
            self.assertEqual((code, self.last_line(out)), (0, "uniform"), out)
        self.assertEqual(self.get("index.html"),
                         CSS.replace(b"a.css", b"a.css?v=" + self.T + b"b")
                         + foreign)

    def test_defect_later_date_in_the_tree(self):
        later = (self.day + timedelta(days=9)).strftime("%Y%m%d")
        self.put("index.html",
                 CSS.replace(b"a.css", b"a.css?v=" + later.encode()))
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("token: " + later + "a\n", out)
        self.assertIn("later date than today: " + later, out)

    def test_defect_suffix_after_z(self):
        for held, want in (("z", "aa"), ("az", "ba"), ("zy", "zz")):
            self.put("index.html", CSS.replace(
                b"a.css", b"a.css?v=" + self.T + held.encode()))
            code, out, _ = self.run_tool()
            self.assertEqual(code, 0, out)
            self.assertIn("token: " + self.TODAY + want + "\n", out)

    def test_d6_two_letter_suffix_ranks_above_one_letter(self):
        self.put("index.html",
                 CSS.replace(b"a.css", b"a.css?v=" + self.T + b"z")
                 + b'<link rel="stylesheet" href="b.css?v=' + self.T + b'aa">')
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("token: " + self.TODAY + "ab\n", out)
        self.assertIn("index.html: 2 refs stamped", out)

    def test_d6_a_date_that_does_not_exist_is_no_date(self):
        self.put("index.html", CSS.replace(b"a.css", b"a.css?v=20261399"))
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("token: " + self.TODAY + "\n", out)
        self.assertNotIn("later date", out)

    def test_d6_no_suffix_left(self):
        page = CSS.replace(b"a.css", b"a.css?v=" + self.T + b"zz")
        self.put("index.html", page)
        code, out, err = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertIn("error:", err)
        self.assertEqual(self.get("index.html"), page)

    def test_defect_token_with_a_space_is_refused(self):
        self.put("index.html", CSS)
        code, out, err = self.run_tool("--token", "a b")
        self.assertEqual(code, 2, out)
        self.assertIn("error:", err)
        self.assertEqual(self.get("index.html"), CSS)

    def test_d6_other_wrong_tokens_are_refused(self):
        self.put("index.html", CSS)
        for bad in ("", "x" * 33, 'a"b', "a'b", "a/b", "a<b", "a&b"):
            code, out, err = self.run_tool("--token", bad)
            self.assertEqual(code, 2, (bad, out, err))
            self.assertEqual(self.get("index.html"), CSS, bad)

    def test_d6_token_held_by_a_ref_is_refused(self):
        page = CSS.replace(b"a.css", b"a.css?v=rel1")
        self.put("index.html", page)
        code, out, err = self.run_tool("--token", "rel1")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("index.html"), page)

    def test_d6_token_with_dots_dash_and_underscore_is_used(self):
        self.put("index.html", CSS)
        code, out, _ = self.run_tool("--token", "1.2.3-rc_1")
        self.assertEqual(code, 0, out)
        self.assertIn(b"a.css?v=1.2.3-rc_1", self.get("index.html"))

    def test_d6_tokens_are_read_from_refs_only(self):
        self.put("index.html",
                 CSS + b"<p>see ?v=20991231 and ?v=" + self.T + b"</p>")
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("token: " + self.TODAY + "\n", out)

    def test_d6_a_run_across_midnight_is_skipped_not_failed(self):
        self.day = self.day - timedelta(days=1)
        with self.assertRaises(unittest.SkipTest):
            self.same_day()

    def test_d6_suffix_sequence_unit(self):
        mod = self.tool()
        pairs = [("", "a"), ("a", "b"), ("y", "z"), ("z", "aa"), ("aa", "ab"),
                 ("az", "ba"), ("zy", "zz"), ("zz", None)]
        for given, want in pairs:
            self.assertEqual(mod.next_suffix(given), want, given)


class TestD7Check(Base):
    """D7: --check writes nothing and ends with uniform or DRIFT."""

    def test_d7_uniform_check_writes_nothing(self):
        page = CSS.replace(b"a.css", b"a.css?v=" + self.T)
        path = self.put("index.html", page)
        self.put("sub/p.html", page)
        os.utime(path, (1000000000, 1000000000))
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.last_line(out), "uniform")
        self.assertIn("token " + self.TODAY + ": 2 refs", out)
        self.assertEqual(os.stat(path).st_mtime, 1000000000)
        self.assertEqual(self.get("index.html"), page)

    def test_defect_token_1_2_3_on_a_local_file_is_drift(self):
        page = (CSS.replace(b"a.css", b"a.css?v=" + self.T)
                + b'<script src="js/b.js?v=1.2.3"></script>')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.last_line(out), "DRIFT")
        self.assertIn("js/b.js?v=1.2.3", out)

    def test_d7_check_lists_refs_with_no_token_and_foreign_queries(self):
        page = (CSS.replace(b"a.css", b"a.css?v=" + self.T)
                + b'<script src="js/b.js"></script>'
                + b'<link rel="stylesheet" href="e.css?lang=en">')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("no token: index.html: js/b.js", out)
        self.assertIn("foreign query: index.html: e.css?lang=en", out)
        self.assertEqual(self.last_line(out), "DRIFT")
        self.assertEqual(self.get("index.html"), page)

    def test_d7_check_with_nothing_to_bump(self):
        self.put("index.html", b"<p>no refs</p>")
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.last_line(out), "nothing to bump")

    def test_d7_check_with_a_skipped_page_is_drift_and_2(self):
        self.put("a.html", CSS.replace(b"a.css", b"a.css?v=r1"))
        self.put("b.html", WIDE_CSS.encode("utf-16"))
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: b.html: UTF-16 byte order mark", out)
        self.assertIn("token r1: 1 ref", out)
        self.assertEqual(self.last_line(out), "DRIFT")

    def test_d7_main_token_comes_first_on_a_tie(self):
        page = b"".join(b'<link rel="stylesheet" href="%s.css?v=%s">'
                        % (name, token) for name, token in
                        ((b"a", b"BBB"), (b"b", b"BBB"), (b"c", b"AAA"),
                         (b"d", b"AAA")))
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        lines = out.splitlines()
        tokens = [l for l in lines if l.startswith("token ")]
        others = [l for l in lines if l.startswith("other token: ")]
        self.assertEqual(tokens, ["token BBB: 2 refs", "token AAA: 2 refs"])
        self.assertEqual(others, ["other token: index.html: c.css?v=AAA",
                                  "other token: index.html: d.css?v=AAA"])


class TestD8DryRun(Base):
    """D8: a dry run reports a bump and writes nothing."""

    def test_d8_dry_run_writes_nothing_and_says_so_first(self):
        self.put("index.html", CSS)
        before = self.files()
        code, out, _ = self.run_tool("--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out.splitlines()[0])
        self.assertIn("index.html: 1 ref stamped", out)
        self.assertIn("stragglers: 0", out)
        self.assertEqual(self.get("index.html"), CSS)
        self.assertEqual(self.files(), before)

    @unittest.skipIf(is_root(), "root can write a read-only page")
    def test_d8_dry_run_sees_a_read_only_page(self):
        page = CSS.replace(b"a.css", b"a.css?v=20200101")
        self.put("a.html", page)
        path = self.put("b.html", page)
        os.chmod(path, stat.S_IREAD)
        self.addCleanup(os.chmod, path, stat.S_IREAD | stat.S_IWRITE)
        dry_code, dry, _ = self.run_tool("--dry-run")
        self.assertEqual(dry_code, 2, dry)
        self.assertIn("skipped: b.html: could not be written: "
                      "the page is read-only", dry)
        self.assertIn("straggler: b.html: css/a.css?v=20200101", dry)
        self.assertEqual(self.get("a.html"), page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, dry_code, out)
        self.assertEqual(dry.splitlines()[1:], out.splitlines()[1:])


class TestD9Verify(Base):
    """D9: the verify reads the pages from disk again."""

    @unittest.skipIf(is_root(), "root can write a read-only page")
    def test_d9_page_that_cannot_be_written_gives_stragglers(self):
        page = CSS.replace(b"a.css", b"a.css?v=20200101")
        self.put("a.html", page)
        path = self.put("b.html", page)
        os.chmod(path, stat.S_IREAD)
        self.addCleanup(os.chmod, path, stat.S_IREAD | stat.S_IWRITE)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertIn("stragglers: 1", out)
        self.assertIn("straggler: b.html: css/a.css?v=20200101", out)
        self.assertIn("skipped: b.html: could not be written", out)
        self.assertEqual(self.get("b.html"), page)

    def test_d9_stragglers_alone_give_2(self):
        mod = self.tool()
        self.put("index.html", CSS)
        with mock.patch.object(mod, "write_page",
                               lambda path, text, old_text: None):
            code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        self.assertIn("pages changed: 1, refs stamped: 1, foreign queries: 0,"
                      " skipped: 0", out)
        self.assertIn("stragglers: 1\nstraggler: index.html: css/a.css\n", out)
        self.assertEqual(self.get("index.html"), CSS)


class TestD10Exit(Base):
    """D10: exit codes, and errors on stderr."""

    def test_defect_missing_root_is_a_failure(self):
        missing = os.path.join(self.tmp.name, "does_not_exist")
        code, out, err = self.run_tool("--root", missing, root=False)
        self.assertEqual(code, 2, out)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("error:"), err)

    def test_d10_root_that_is_a_file_and_a_wrong_option(self):
        path = self.put("index.html", CSS)
        code, out, err = self.run_tool("--root", path, root=False)
        self.assertEqual(code, 2, out)
        for wrong in (["--no-such-option"], ["--check", "--dry-run"],
                      ["--check", "--token", "r2"]):
            code, out, err = self.run_tool(*wrong)
            self.assertEqual(code, 2, (wrong, out, err))
        self.assertEqual(self.get("index.html"), CSS)

    def test_d10_no_exit_code_is_printed(self):
        self.put("index.html", CSS)
        code, out, err = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        self.assertNotIn("exit", (out + err).lower())

    def test_d10_page_that_cannot_be_read(self):
        mod = self.tool()
        self.put("a.html", CSS)
        self.put("b.html", CSS)
        real_open = open

        def fake_open(path, *args, **kw):
            if os.path.basename(path) == "b.html":
                raise PermissionError(13, "Permission denied")
            return real_open(path, *args, **kw)

        mod.open = fake_open
        code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: b.html: could not be read: Permission denied",
                      out)
        self.assertIn(b"?v=" + self.T, self.get("a.html"))
        self.assertEqual(self.get("b.html"), CSS)
        code, out, _ = self.run_inside(mod, "--check")
        self.assertEqual((code, self.last_line(out)), (2, "DRIFT"), out)

    @unittest.skipIf(os.name == "nt" or is_root(), "POSIX, not as root")
    def test_d10_page_at_mode_000_cannot_be_read(self):
        self.put("a.html", CSS)
        path = self.put("b.html", CSS)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: b.html: could not be read", out)


class TestD11Root(Base):
    """D11: the script needs --root."""

    def test_d11_root_is_required(self):
        self.put("index.html", CSS)
        code, out, err = self.run_tool(root=False, cwd=self.root)
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("index.html"), CSS)


class TestD12Output(Base):
    """D12: fixed lines, relative paths, forward slashes."""

    NOTE = ("note: index.html loads an ES module. This tool does not version "
            "the imports inside JS and CSS files.")

    def golden_site(self):
        self.put("index.html",
                 b'<link rel="stylesheet" href="css/a.css?v=20200101">\n'
                 b'<script type="module" src="js/m.js"></script>\n'
                 b'<link rel="stylesheet" href="e.css?lang=en">\n')
        self.put("sub/p.html", b'<link rel="icon" href="favicon.ico">\n')
        self.put("b.html", WIDE_CSS.encode("utf-16"))

    def test_d12_paths_are_relative_with_forward_slashes(self):
        self.put("sub/deep/p.html", CSS)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertIn("sub/deep/p.html: 1 ref stamped", out)
        self.assertNotIn("\\", out)
        self.assertNotIn(self.tmp.name, out)

    def test_d12_same_lines_in_every_run_of_a_mode(self):
        self.put("index.html", CSS)
        self.put("b/p.html", CSS.replace(b"a.css", b"a.css?v=1"))
        first = self.run_tool("--check")
        self.assertEqual(first, self.run_tool("--check"))
        dry = self.run_tool("--dry-run")
        self.assertEqual(dry, self.run_tool("--dry-run"))

    def test_d12_es_module_note_once_per_page(self):
        page = (b'<script type="module" src="m.js"></script>'
                b'<script type="module">import "./n.js";</script>')
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        notes = [l for l in out.splitlines()
                 if "index.html" in l and "ES module" in l]
        self.assertEqual(len(notes), 1, out)

    def test_defect_empty_site(self):
        code, out, _ = self.run_tool()
        self.assertEqual((code, self.last_line(out)), (1, "nothing to bump"))
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (1, "nothing to bump"))
        self.assertEqual(self.files(), [])

    def test_d12_full_output_of_each_mode(self):
        self.golden_site()
        check = "\n".join([
            "mode: check",
            "pages: 3",
            "token 20200101: 1 ref",
            "no token: index.html: js/m.js",
            "no token: sub/p.html: favicon.ico",
            "foreign query: index.html: e.css?lang=en",
            "skipped: b.html: UTF-16 byte order mark",
            self.NOTE,
            "refs: 3, tokens: 1, no token: 2, foreign queries: 1, skipped: 1",
            "DRIFT", ""])
        self.assertEqual(self.run_tool("--check"), (2, check, ""))
        rest = [
            "pages: 3",
            "token: " + self.TODAY,
            "index.html: 2 refs stamped",
            "sub/p.html: 1 ref stamped",
            "foreign query: index.html: e.css?lang=en",
            "skipped: b.html: UTF-16 byte order mark",
            self.NOTE,
            "pages changed: 2, refs stamped: 3, foreign queries: 1, "
            "skipped: 1",
            "stragglers: 0", ""]
        dry = "\n".join(["mode: dry run, no page is written"] + rest)
        self.assertEqual(self.run_tool("--dry-run"), (2, dry, ""))
        bump = "\n".join(["mode: bump"] + rest)
        self.assertEqual(self.run_tool(), (2, bump, ""))

    def test_d12_full_output_of_a_clean_site(self):
        self.put("index.html", CSS + b'<link rel="stylesheet" href="e.css?lang=en">')
        self.put("old.html", CSS.replace(b"a.css", b"a.css?v=29991231"))
        bump = "\n".join([
            "mode: bump",
            "pages: 2",
            "token: 29991231a",
            "note: the site holds a later date than today: 29991231. "
            "The new token goes on from it.",
            "index.html: 1 ref stamped",
            "old.html: 1 ref stamped",
            "foreign query: index.html: e.css?lang=en",
            "pages changed: 2, refs stamped: 2, foreign queries: 1, "
            "skipped: 0",
            "stragglers: 0", ""])
        self.assertEqual(self.run_tool(), (0, bump, ""))
        check = "\n".join([
            "mode: check",
            "pages: 2",
            "token 29991231a: 2 refs",
            "foreign query: index.html: e.css?lang=en",
            "refs: 2, tokens: 1, no token: 0, foreign queries: 1, skipped: 0",
            "uniform", ""])
        self.assertEqual(self.run_tool("--check"), (0, check, ""))
        empty = os.path.join(self.tmp.name, "empty")
        os.mkdir(empty)
        code, out, err = self.run_tool("--root", empty, "--dry-run",
                                       root=False)
        self.assertEqual((code, out, err), (1, "mode: dry run, no page is "
                                            "written\npages: 0\nnothing to "
                                            "bump\n", ""))

    def test_d12_a_line_break_in_a_url_stays_on_one_line(self):
        page = (b'<link rel="stylesheet" href="css/\r\nmain.css">\n'
                b'<link rel="stylesheet" href="c.css?v=r1">\n')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("no token: index.html: css/\\r\\nmain.css\n", out)
        self.assertNotIn("\nmain.css", out)


class TestD13Source(Base):
    """D13: version, docstring, and the source rules."""

    def source(self, path):
        with open(path, "rb") as fh:
            return fh.read()

    def test_d13_version_option(self):
        proc = subprocess.run([sys.executable, "-B", SCRIPT, "--version"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"1.1.0", proc.stdout)
        tree = ast.parse(self.source(SCRIPT))
        values = [n.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", "") == "VERSION" for t in n.targets)]
        self.assertTrue(values and values[0].value == "1.1.0")

    def test_d13_help_names_the_site_option(self):
        proc = subprocess.run([sys.executable, "-B", SCRIPT, "--help"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"--root SITE", proc.stdout)
        self.assertIn(b"--exclude FOLDER", proc.stdout)

    def test_d13_docstring_states_usage_options_exit_codes_and_limits(self):
        doc = ast.get_docstring(ast.parse(self.source(SCRIPT))) or ""
        for word in ("--root", "--token", "--dry-run", "--check", "--exclude",
                     "--version", "Exit codes", "@import", "srcset",
                     "inline styles", "build tool"):
            self.assertIn(word, doc)

    def test_d13_sources_parse_as_python_39_and_are_ascii(self):
        for path in (SCRIPT, os.path.abspath(__file__)):
            data = self.source(path)
            ast.parse(data, feature_version=(3, 9))
            self.assertEqual([b for b in data if b > 127], [], path)

    def test_d13_sources_hold_no_banned_word(self):
        """House style of the author. A fork can delete this test.

        The two source files hold no word of a short list. The test checks
        nothing the script does."""
        words = ["sh" + "ip", "ki" + "ll", "lever" + "age", "la" + "nd",
                 "ju" + "st", "sim" + "ply", "rea" + "lly", "actu" + "ally",
                 "del" + "ve", "seam" + "less", "rob" + "ust"]
        pattern = re.compile(r"\b(" + "|".join(words) + r")\b", re.I)
        for path in (SCRIPT, os.path.abspath(__file__)):
            text = self.source(path).decode("ascii", "replace")
            self.assertEqual(pattern.findall(text), [], path)


def bumped(data):
    """Return page bytes with the r1 and 20200101 tokens set to r2."""
    return data.replace(b"?v=r1", b"?v=r2").replace(b"?v=20200101", b"?v=r2")


class TestD14Foreign(Base):
    """D14: svg and math, and the parts of them that hold HTML."""

    def test_d14_html_inside_svg_and_math_keeps_them_open(self):
        bodies = {
            "f1.html": (b"<svg viewBox='0 0 10 10'><g><foreignObject width='9'"
                        b" height='9'><div><span>Start</span></div>"
                        b"</foreignObject><script href='diagram.js'/></g>"
                        b"</svg>\n"),
            "f2.html": b"<svg><desc><p>A logo</p></desc><style/></svg>\n",
            "f3.html": b"<math><mi><b>x</b></mi><style/></math>\n",
            "f4.html": (b"<math><annotation-xml encoding='text/html'><div>x"
                        b"</div></annotation-xml><style/></math>\n"),
            "f5.html": (b"<svg><title><link rel=stylesheet href=t.css>"
                        b"</title><style/></svg>\n"),
            "f6.html": (b"<svg><foreignObject><svg><p>x</p></foreignObject>"
                        b"<style/></svg>\n"),
            "f7.html": (b"<svg><title><title>x</title><style/><link"
                        b" rel=stylesheet href=in.css></style></title>"
                        b"</svg>\n"),
        }
        for rel, body in bodies.items():
            self.put(rel, HEAD + body + LATE + b"\n")
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        for rel, body in bodies.items():
            want = (bumped(HEAD + body + LATE + b"\n")
                    .replace(b"'diagram.js'", b"'diagram.js?v=r2'")
                    .replace(b"href=t.css>", b"href=t.css?v=r2>"))
            self.assertEqual(self.get(rel), want, rel)
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (0, "uniform"), out)

    def test_d14_tags_that_end_svg_and_math(self):
        page = (HEAD + b"<svg><font color=red>x</font><script src='z.js'/>"
                + LATE + b"\n<svg></p><script src='y.js'/>"
                b"<link rel=stylesheet href=in.css></script>\n"
                b"<svg><font>x</font><script src='k.js'/></svg>"
                b"<link rel=stylesheet href=after.css>\n")
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        want = (page.replace(b"?v=r1", b"?v=r2")
                .replace(b"'z.js'", b"'z.js?v=r2'")
                .replace(b"'y.js'", b"'y.js?v=r2'")
                .replace(b"'k.js'", b"'k.js?v=r2'")
                .replace(b"after.css>", b"after.css?v=r2>"))
        self.assertEqual(self.get("index.html"), want)

    def test_d14_cdata_in_svg_runs_to_its_end(self):
        page = (b"<svg><![CDATA[ a > b <link rel=stylesheet href=cd.css> ]]>"
                b"</svg>\n<![CDATA[ c > <link rel=stylesheet href=html.css> ]]>"
                b"\n<link rel=stylesheet href=after.css>\n")
        self.put("index.html", page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.get("index.html"),
                         stamped(page, (b"html.css", b"after.css"), self.T))


class TestD15SoftEnds(Base):
    """D15: a pre or code that its own end tag does not close."""

    def test_d15_unclosed_code_keeps_the_refs_a_browser_loads(self):
        bodies = {
            "s1.html": b"<main><p>Run <code>npm i<p>Next.</p>" + LATE
                       + b"</main>\n",
            "s2.html": b"<div><span><code>Ctrl</span>" + LATE + b"</div>\n",
            "s3.html": b"<ul><li><code>npm i<li>" + LATE + b"</li></ul>\n",
            "s4.html": b"<table><tr><td><code>x<td>" + LATE
                       + b"</td></tr></table>\n",
            "s5.html": b"<p>See <a href='#'><code>api()</a>" + LATE
                       + b"</p>\n",
        }
        for rel, body in bodies.items():
            self.put(rel, HEAD + body)
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (1, "DRIFT"), out)
        self.assertIn("token 20200101: 5 refs\n", out)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertIn("stragglers: 0\n", out)
        for rel, body in bodies.items():
            self.assertEqual(self.get(rel), bumped(HEAD + body), rel)


class TestD16Race(Base):
    """D16: a page that changes between the read and the write."""

    def test_d16_a_page_saved_during_the_run_keeps_the_new_text(self):
        mod = self.tool()
        self.put("index.html", HEAD + b"<p>old text</p>\n")
        edited = HEAD + b"<p>new text from the editor</p>\n"
        real = mod.write_problem

        def editor(path):
            with open(path, "wb") as fh:
                fh.write(edited)
            return real(path)

        with mock.patch.object(mod, "write_problem", editor):
            code, out, _ = self.run_inside(mod, "--token", "r2")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("index.html"), edited)
        self.assertIn("skipped: index.html: could not be written: the page "
                      "changed during the run\n", out)
        self.assertIn("straggler: index.html: css/a.css?v=r1\n", out)
        self.assertEqual(os.listdir(self.root), ["index.html"])

    def test_d16_a_page_deleted_during_the_run_is_gone(self):
        mod = self.tool()
        real_problem = mod.write_problem
        real_keep = mod.keep_attributes

        def remove_first(path):
            os.remove(path)
            return real_problem(path)

        def remove_after_check(path):
            problem = real_problem(path)
            os.remove(path)
            return problem

        def remove_late(tmp, old):
            os.remove(os.path.join(self.root, "index.html"))
            return real_keep(tmp, old)

        runs = [("write_problem", remove_first, []),
                ("write_problem", remove_first, ["--dry-run"]),
                ("write_problem", remove_after_check, []),
                ("keep_attributes", remove_late, [])]
        for attr, fake, mode in runs:
            self.put("index.html", HEAD)
            with mock.patch.object(mod, attr, fake):
                code, out, _ = self.run_inside(mod, "--token", "r2", *mode)
            self.assertEqual(code, 2, (attr, mode, out))
            self.assertIn("skipped: index.html: could not be written: the "
                          "page is gone\n", out)
            self.assertEqual(os.listdir(self.root), [], (attr, mode))


class TestD17StampBytes(Base):
    """D17: a bump puts the token in and keeps every other byte."""

    def test_d17_empty_queries_and_bare_v_keep_their_bytes(self):
        page = (b'<link rel="stylesheet" href="a.css?\t#x">\n'
                b'<link rel="stylesheet" href="b.css?\r\n#x">\n'
                b'<link rel="stylesheet" href="c.css?\tv">\n'
                b'<link rel="stylesheet" href="d.css?x=1&\nv">\n'
                b'<link rel="stylesheet" href="e.css&quest;">\n'
                b'<link rel="stylesheet" href="f.css&#63;#top">\n')
        want = (b'<link rel="stylesheet" href="a.css?\tv=r2#x">\n'
                b'<link rel="stylesheet" href="b.css?\r\nv=r2#x">\n'
                b'<link rel="stylesheet" href="c.css?\tv=r2">\n'
                b'<link rel="stylesheet" href="d.css?x=1&\nv=r2">\n'
                b'<link rel="stylesheet" href="e.css&quest;v=r2">\n'
                b'<link rel="stylesheet" href="f.css&#63;v=r2#top">\n')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertIn("index.html: 6 refs stamped\n", out)
        self.assertEqual(self.get("index.html"), want)
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (0, "uniform"), out)
        self.assertIn("token r2: 6 refs\n", out)


class TestD18TempFile(Base):
    """D18: the temp file gets a bounded number of tries."""

    def deny_temp(self, mod, error):
        calls = []
        real_open = os.open

        def fake(path, flags, *args, **kw):
            if os.path.basename(path).startswith(".cache_bump_"):
                calls.append(path)
                if len(calls) > 150:
                    raise RuntimeError("the temp file loop does not end")
                raise error
            return real_open(path, flags, *args, **kw)

        with mock.patch.object(mod.os, "open", fake):
            result = self.run_inside(mod)
        return result, calls

    def test_d18_a_folder_that_forbids_new_files_fails_at_once(self):
        mod = self.tool()
        self.put("index.html", CSS)
        (code, out, _), calls = self.deny_temp(
            mod, PermissionError(13, "Permission denied"))
        self.assertEqual(code, 2, out)
        self.assertEqual(len(calls), 1)
        self.assertIn("skipped: index.html: could not be written: "
                      "Permission denied\n", out)
        self.assertEqual(self.get("index.html"), CSS)

    def test_d18_a_taken_temp_name_gets_a_hundred_tries(self):
        mod = self.tool()
        self.put("index.html", CSS)
        (code, out, _), calls = self.deny_temp(
            mod, FileExistsError(17, "File exists"))
        self.assertEqual(code, 2, out)
        self.assertEqual(len(calls), 100)
        self.assertEqual(len(set(calls)), 100)
        self.assertIn("skipped: index.html: could not be written: no free "
                      "temp file name\n", out)
        self.assertEqual(self.get("index.html"), CSS)


class TestD19FileReport(Base):
    """D19: file problems that a check, a dry run and a bump report."""

    def test_d19_a_folder_that_cannot_be_read_makes_the_check_drift(self):
        mod = self.tool()
        self.put("a.html", CSS.replace(b"a.css", b"a.css?v=r1"))
        self.put("locked/b.html", CSS)
        locked = os.path.normcase(os.path.join(self.root, "locked"))
        real = os.scandir

        def scandir(path="."):
            if os.path.normcase(os.path.abspath(path)) == locked:
                raise PermissionError(13, "Permission denied", path)
            return real(path)

        with mock.patch.object(mod.os, "scandir", scandir):
            code, out, _ = self.run_inside(mod, "--check")
            self.assertEqual(code, 2, out)
            self.assertIn("skipped: locked/: could not be read: Permission "
                          "denied\n", out)
            self.assertIn("skipped: 1\nDRIFT\n", out)
            code, out, _ = self.run_inside(mod, "--token", "r2")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.get("locked/b.html"), CSS)

    @unittest.skipUnless(os.name == "nt", "Windows file attributes only")
    def test_d19_a_failed_attribute_copy_keeps_the_page(self):
        import ctypes
        k32 = ctypes.windll.kernel32
        hidden = self.put("h.html", CSS)
        k32.SetFileAttributesW(hidden, 0x2)
        self.addCleanup(k32.SetFileAttributesW, hidden, 0x80)
        mod = self.tool()
        with mock.patch.object(k32, "SetFileAttributesW",
                               lambda path, bits: 0):
            code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: h.html: could not be written: ", out)
        self.assertEqual(self.get("h.html"), CSS)
        self.assertTrue(os.stat(hidden).st_file_attributes & 0x2)
        self.assertEqual(os.listdir(self.root), ["h.html"])

    def test_d19_a_folder_without_write_right_shows_in_a_dry_run(self):
        mod = self.tool()
        self.put("index.html", CSS)
        real = os.access
        root = os.path.normcase(self.root)

        def access(path, mode, *args, **kw):
            if (mode == os.W_OK
                    and os.path.normcase(os.path.abspath(path)) == root):
                return False
            return real(path, mode, *args, **kw)

        with mock.patch.object(mod.os, "access", access):
            code, out, _ = self.run_inside(mod, "--dry-run")
        self.assertEqual(code, 2, out)
        self.assertIn("skipped: index.html: could not be written: its folder "
                      "is read-only\n", out)
        self.assertIn("straggler: index.html: css/a.css\n", out)

    @unittest.skipUnless(os.name == "nt", "Windows rights only")
    def test_d19_a_page_whose_rights_forbid_a_write_is_skipped(self):
        mod = self.tool()
        page = os.path.normcase(self.put("index.html", CSS))
        self.put("b.html", CSS)
        real_open = os.open

        def fake(path, flags, *args, **kw):
            if (os.path.normcase(path) == page
                    and flags & (os.O_WRONLY | os.O_RDWR)):
                raise PermissionError(13, "Permission denied", path)
            return real_open(path, flags, *args, **kw)

        with mock.patch.object(mod.os, "open", fake):
            dry = self.run_inside(mod, "--dry-run")
            bump = self.run_inside(mod)
        self.assertEqual((dry[0], bump[0]), (2, 2), dry[1] + bump[1])
        self.assertIn("skipped: index.html: could not be written: Permission "
                      "denied\n", dry[1])
        self.assertEqual(dry[1].splitlines()[1:], bump[1].splitlines()[1:])
        self.assertEqual(self.get("index.html"), CSS)
        self.assertIn(b"?v=" + self.T, self.get("b.html"))


class TestD20Pins(Base):
    """D20: scanner and URL rules that a mutant of the script broke."""

    def test_d20_scanner_rules(self):
        pages = {
            "m1.html": (b"<pre><pre>a</pre><link rel=stylesheet href=in.css>"
                        b"</pre><link rel=stylesheet href=after.css>\n",
                        (b"after.css",)),
            "m2.html": (b'<svg></svg><script src="a.js"/><link rel=stylesheet'
                        b" href=in.css></script><link rel=stylesheet"
                        b" href=after.css>\n", (b"a.js", b"after.css")),
            "m4.html": (b"<script><!--<script>--></script><link rel=stylesheet"
                        b" href=after.css>\n", (b"after.css",)),
            "m10.html": (b"<script><!--<script><!--</script><link"
                         b" rel=stylesheet href=in.css></script><link"
                         b" rel=stylesheet href=after.css>\n",
                         (b"after.css",)),
        }
        for rel, (page, _) in pages.items():
            self.put(rel, page)
        code, out, _ = self.run_tool()
        self.assertEqual(code, 0, out)
        for rel, (page, names) in pages.items():
            self.assertEqual(self.get(rel), stamped(page, names, self.T), rel)

    def test_d20_url_rules(self):
        page = (b'<link rel="stylesheet" href="sp.css ">'
                b'<link rel="stylesheet" href="tb.css\t">'
                b'<link rel="stylesheet" href="t.css?\tv=1">'
                b'<link rel="stylesheet" href="q.css&quest;v=1">'
                b'<link rel="stylesheet" href="e.css?v&equals;1">'
                b'<link rel="stylesheet" href="n.css&num;top">'
                b'<link rel="stylesheet" href="s.css?v=1&semi;lang=en">')
        want = (b'<link rel="stylesheet" href="sp.css?v=r2 ">'
                b'<link rel="stylesheet" href="tb.css?v=r2\t">'
                b'<link rel="stylesheet" href="t.css?\tv=r2">'
                b'<link rel="stylesheet" href="q.css&quest;v=r2">'
                b'<link rel="stylesheet" href="e.css?v&equals;r2">'
                b'<link rel="stylesheet" href="n.css?v=r2&num;top">'
                b'<link rel="stylesheet" href="s.css?v=r2&semi;lang=en">')
        self.put("index.html", page)
        code, out, _ = self.run_tool("--token", "r2")
        self.assertEqual(code, 0, out)
        self.assertIn("index.html: 7 refs stamped\n", out)
        self.assertEqual(self.get("index.html"), want)
        self.put("index.html", b'<link rel="stylesheet" href="a.css?v=r1">'
                               b'<link rel="stylesheet" href="b.css?v=r\t1">')
        code, out, _ = self.run_tool("--check")
        self.assertEqual((code, self.last_line(out)), (0, "uniform"), out)
        self.assertIn("token r1: 2 refs\n", out)


class TestD21ExcludeCase(Base):
    """D21: an --exclude path must match a folder the walk meets."""

    def test_d21_a_path_in_another_letter_case_is_refused_on_macos(self):
        mod = self.tool()
        self.put("docs/old/p.html", CSS)
        self.put("index.html", CSS)
        # posixpath.normcase keeps the letter case, as on macOS.
        with mock.patch.object(mod.os.path, "normcase", posixpath.normcase):
            code, out, err = self.run_inside(mod, "--exclude", "Docs/Old")
        self.assertEqual((code, out), (2, ""), err)
        self.assertTrue(err.startswith("error: --exclude "), err)
        self.assertEqual(self.get("docs/old/p.html"), CSS)
        self.assertEqual(self.get("index.html"), CSS)

    def test_d21_a_path_the_walk_never_meets_is_refused(self):
        self.put("node_modules/x/p.html", CSS)
        self.put("index.html", CSS)
        code, out, err = self.run_tool("--exclude", "node_modules/x")
        self.assertEqual((code, out), (2, ""), err)
        self.assertEqual(err, "error: --exclude matched no folder: "
                              "node_modules/x\n")
        self.assertEqual(self.get("index.html"), CSS)


class TestD22NothingRead(Base):
    """D22: a skipped page with no ref in the pages read."""

    def test_d22_a_skip_with_no_ref_read_is_drift_in_a_check(self):
        self.put("a.html", b"<p>no refs</p>")
        self.put("b.html", "<link rel=stylesheet href=x.css?v=1>"
                 .encode("utf-16"))
        check = "\n".join([
            "mode: check", "pages: 2",
            "skipped: b.html: UTF-16 byte order mark",
            "refs: 0, tokens: 0, no token: 0, foreign queries: 0, skipped: 1",
            "DRIFT", ""])
        self.assertEqual(self.run_tool("--check"), (2, check, ""))
        rest = ["pages: 2", "skipped: b.html: UTF-16 byte order mark",
                "nothing to bump in the pages read", ""]
        dry = "\n".join(["mode: dry run, no page is written"] + rest)
        self.assertEqual(self.run_tool("--dry-run"), (2, dry, ""))
        bump = "\n".join(["mode: bump"] + rest)
        self.assertEqual(self.run_tool(), (2, bump, ""))


class TestD23Interrupt(Base):
    """D23: no temp file stays unnamed in the site."""

    def test_d23_ctrl_c_during_a_write_leaves_no_temp_file(self):
        mod = self.tool()

        def stop(*args, **kw):
            raise KeyboardInterrupt

        for step in ("fsync", "replace"):
            self.put("index.html", CSS)
            with mock.patch.object(mod.os, step, stop):
                with self.assertRaises(KeyboardInterrupt):
                    self.run_inside(mod)
            self.assertEqual(os.listdir(self.root), ["index.html"], step)
            self.assertEqual(self.get("index.html"), CSS, step)

    def test_d23_a_temp_file_that_stays_is_named(self):
        mod = self.tool()
        self.put("index.html", CSS)

        def no(*args, **kw):
            raise PermissionError(13, "Access is denied")

        with mock.patch.object(mod.os, "replace", no):
            with mock.patch.object(mod.os, "remove", no):
                code, out, _ = self.run_inside(mod)
        self.assertEqual(code, 2, out)
        left = [n for n in os.listdir(self.root) if n != "index.html"]
        self.assertEqual(len(left), 1, left)
        self.assertIn("skipped: index.html: could not be written: Access is "
                      "denied. Its temp file %s stays\n" % left[0], out)
        for mode in (["--check"], ["--dry-run"]):
            code, out, _ = self.run_tool(*mode)
            self.assertIn("note: %s is a temp file of this tool. Delete it "
                          "before the upload.\n" % left[0], out)


class TestD24Tie(Base):
    """D24: on a tie a later suffix of the same date is the main token."""

    def test_d24_two_letter_suffix_wins_a_tie(self):
        self.put("a.html", CSS.replace(b"a.css", b"a.css?v=20261125z"))
        self.put("b.html", CSS.replace(b"a.css", b"a.css?v=20261125aa"))
        code, out, _ = self.run_tool("--check")
        self.assertEqual(code, 1, out)
        tokens = [l for l in out.splitlines() if l.startswith("token ")]
        self.assertEqual(tokens, ["token 20261125aa: 1 ref",
                                  "token 20261125z: 1 ref"])
        self.assertIn("other token: a.html: css/a.css?v=20261125z\n", out)


class TestSpeed(Base):
    """The scan time grows in step with the size of the page."""

    def test_many_open_svg_parts_scan_in_time(self):
        mod = self.tool()
        text = ("<svg><foreignObject>" * 20000 + "</math>" * 20000
                + '<link rel="stylesheet" href="a.css">')
        start = time.time()
        refs, _ = mod.scan(text)
        self.assertLess(time.time() - start, 3.0)
        self.assertEqual([r.url for r in refs], ["a.css"])

    def test_many_query_parameters_scan_in_time(self):
        mod = self.tool()
        text = ('<link rel="stylesheet" href="a.css?v=1' + ";a=1" * 30000
                + '">')
        start = time.time()
        refs, _ = mod.scan(text)
        self.assertLess(time.time() - start, 3.0)
        self.assertEqual([r.values for r in refs], [["1"]])

    def test_many_comments_scan_in_time(self):
        mod = self.tool()
        text = ('<link rel="stylesheet" href="a.css">'
                + "<!-- c --><p>row</p>" * 100000
                + '<link rel="stylesheet" href="b.css">')
        start = time.time()
        refs, _ = mod.scan(text)
        self.assertLess(time.time() - start, 3.0)
        self.assertEqual([r.url for r in refs], ["a.css", "b.css"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
