"""Tests for scripts/xpath, the agent's only way to run xq.

xq opens any file named after its query, so an allowlisted xq is a
read of every file the user can read.  xpath answers a query against
standard input, or against `.scratch/<name>` in the current directory
(a git checkout's top), and passes xq nothing that xq could take for
a file.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, os.pardir, "scripts", "xpath")

DOC = (b'<r><package name="kernel"><version epoch="0" ver="1" rel="2"/>'
       b'<changelog author="a [1-2]">CVE-1 fix</changelog></package>'
       b'<package name="vim"><changelog author="b [3-4]">other'
       b'</changelog></package></r>')
SECRET = b"<r><secret>do not print</secret></r>"


# Where the helper itself looks for xq.
HELPER_PATH = "/bin:/usr/bin:/usr/local/bin:/usr/pkg/bin"


class XpathCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="xpath-test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.work = os.path.join(self.tmp, "work")
        os.makedirs(os.path.join(self.work, ".git"))
        os.makedirs(os.path.join(self.work, ".scratch"))
        self.outside = os.path.join(self.tmp, "outside.xml")
        with open(self.outside, "wb") as f:
            f.write(SECRET)
        self.write(".scratch/doc.xml", DOC)

    def write(self, name, data):
        with open(os.path.join(self.work, name), "wb") as f:
            f.write(data)

    def run_xpath(self, *args, data=DOC, cwd=None):
        return subprocess.run(
            [SCRIPT] + list(args),
            input=data,
            capture_output=True,
            cwd=cwd or self.work,
            timeout=30,
        )

    def assert_refused(self, *args, status=None, data=DOC, cwd=None):
        res = self.run_xpath(*args, data=data, cwd=cwd)
        if status is None:
            self.assertNotEqual(res.returncode, 0, res)
        else:
            self.assertEqual(res.returncode, status, res)
        self.assertEqual(res.stdout, b"", args)
        self.assertTrue(b"xpath: " in res.stderr
                        or b"Usage:\txpath " in res.stderr, res.stderr)
        self.assertNotIn(b"do not print", res.stderr)
        return res


class XpathRefusalTest(XpathCase):
    """What the helper refuses before it would run xq."""

    def test_file_operand_is_refused(self):
        # xq would read the path after the query and ignore stdin.
        for args in (("/", self.outside),
                     ("--", "/", self.outside),
                     ("-n", "/", self.outside),
                     (self.outside, "/"),
                     ("/", "--", self.outside),
                     ("-s", "doc.xml", "/", self.outside),
                     ("/", ""),
                     ()):
            with self.subTest(args=args):
                res = self.assert_refused(*args, status=2)
                self.assertIn(b"Usage:", res.stderr)

    def test_xq_options_are_not_passed_on(self):
        # None of xq's own options is xpath's: -x, -q and -e take a
        # query, and a wrapper that passed them on would hand xq the
        # query that follows as its file.
        for opt in ("-x", "-q", "-e", "-a", "-m", "-j", "-c", "-d",
                    "--xpath", "--query", "--node", "--json"):
            for args in ((opt, "/", self.outside), (opt, self.outside),
                         (opt + "=/", self.outside)):
                with self.subTest(args=args):
                    self.assert_refused(*args, status=2)

    def test_empty_query_is_refused(self):
        self.assert_refused("", status=1)
        self.assert_refused("-s", "doc.xml", "", status=1)

    def test_names_that_leave_the_scratch_directory_are_refused(self):
        self.write("top.xml", DOC)
        os.makedirs(os.path.join(self.work, ".scratch", "sub"))
        self.write(".scratch/sub/x.xml", DOC)
        self.write(".scratch/.hidden", DOC)
        for name in ("", "../top.xml", "../../outside.xml", self.outside,
                     "/etc/hostname", "sub/x.xml", "./doc.xml", ".hidden",
                     "-", "-doc.xml", "doc xml", "doc.xml\n", "*",
                     "doc.xml/", "_x", "x\\y"):
            with self.subTest(name=name):
                res = self.assert_refused("-s", name, "/", status=1)
                self.assertIn(b"Invalid name", res.stderr)

    def test_names_are_refused_even_when_the_file_exists(self):
        for name in ("-doc.xml", "_x", "doc xml", "x\\y", "*", ".hidden"):
            self.write(".scratch/" + name, DOC)
            with self.subTest(name=name):
                res = self.assert_refused("-s", name, "/", status=1)
                self.assertIn(b"Invalid name", res.stderr)

    def test_missing_scratch_file_is_refused(self):
        res = self.assert_refused("-s", "nope.xml", "/", status=1)
        self.assertIn(b"No such scratch file", res.stderr)

    def test_symlinked_scratch_file_is_refused(self):
        os.symlink(self.outside,
                   os.path.join(self.work, ".scratch", "link.xml"))
        self.assert_refused("-s", "link.xml", "/", status=1)

    def test_symlinked_scratch_directory_is_refused(self):
        shutil.rmtree(os.path.join(self.work, ".scratch"))
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.makedirs(elsewhere)
        shutil.copy(self.outside, os.path.join(elsewhere, "doc.xml"))
        os.symlink(elsewhere, os.path.join(self.work, ".scratch"))
        self.assert_refused("-s", "doc.xml", "/", status=1)

    def test_directory_and_fifo_are_not_scratch_files(self):
        os.makedirs(os.path.join(self.work, ".scratch", "dir"))
        os.mkfifo(os.path.join(self.work, ".scratch", "fifo"))
        self.assert_refused("-s", "dir", "/", status=1)
        self.assert_refused("-s", "fifo", "/", status=1)

    def test_s_needs_the_top_of_a_git_checkout(self):
        # Elsewhere `.scratch` is not the run's own directory.
        os.makedirs(os.path.join(self.tmp, ".scratch"))
        shutil.copy(self.outside, os.path.join(self.tmp, ".scratch", "x"))
        self.assert_refused("-s", "x", "/", status=1, cwd=self.tmp)

    def test_help_exits_0(self):
        res = self.run_xpath("-h")
        self.assertEqual(res.returncode, 0)
        self.assertTrue(res.stdout.startswith(
            b"Usage:\txpath [-h] [-n] [-s name] query\n"))


@unittest.skipUnless(shutil.which("xq", path=HELPER_PATH),
                     "xq is not installed")
class XpathTest(XpathCase):
    def test_query_answers_from_stdin(self):
        res = self.run_xpath(
            '//package[@name="kernel"]/changelog[contains(., "CVE-1")]'
            '/@author')
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"a [1-2]\n")
        self.assertEqual(res.stderr, b"")

    def test_n_prints_the_node(self):
        res = self.run_xpath("-n", '//package[@name="kernel"]/version')
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout,
                         b'<version epoch="0" ver="1" rel="2"/>\n')

    def test_s_reads_the_scratch_file_not_stdin(self):
        res = self.run_xpath("-s", "doc.xml", "//changelog/@author",
                             data=SECRET)
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"a [1-2]\nb [3-4]\n")
        res = self.run_xpath("-n", "-s", "doc.xml", "//version",
                             data=SECRET)
        self.assertEqual(res.stdout,
                         b'<version epoch="0" ver="1" rel="2"/>\n')

    def test_s_works_in_a_linked_worktree(self):
        # There .git is a file.
        os.rmdir(os.path.join(self.work, ".git"))
        self.write(".git", b"gitdir: /elsewhere\n")
        res = self.run_xpath("-s", "doc.xml", "//changelog/@author")
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"a [1-2]\nb [3-4]\n")

    def test_no_match_prints_nothing_and_exits_0(self):
        res = self.run_xpath("//nothing")
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"")

    def test_no_input_prints_nothing(self):
        # A command run without a pipe gets /dev/null, on which xq
        # itself prints its usage and exits 0.
        for args in (["//a"], ["-n", "//a"]):
            with self.subTest(args=args):
                res = subprocess.run(
                    [SCRIPT] + args, stdin=subprocess.DEVNULL,
                    capture_output=True, cwd=self.work, timeout=30)
                self.assertEqual(res.returncode, 0, res)
                self.assertEqual(res.stdout, b"")
                self.assertEqual(res.stderr, b"")

    def test_xq_s_failure_is_the_exit_status(self):
        res = self.run_xpath("//a[")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(res.stdout, b"")

    def test_query_may_start_with_a_dash(self):
        res = self.run_xpath("--", "-count(//package)")
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"-2\n")

    def test_option_shaped_query_reaches_xq_as_a_query(self):
        # After `--` the argument is the query whatever it looks like:
        # xq must not take it for an option of its own.  As a query
        # each selects nothing or is a number that is not one; handed
        # over bare, xq would print its usage, its version or the
        # document.
        for query in ("--help", "-h", "--version", "-x", "--xpath=/",
                      "--query=r", "-n"):
            with self.subTest(query=query):
                res = self.run_xpath("--", query)
                self.assertIn(res.stdout, (b"", b"NaN\n"))
                self.assertNotIn(b"Usage:", res.stderr)

    def test_stdin_works_anywhere(self):
        res = self.run_xpath("//changelog/@author", cwd=self.tmp)
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"a [1-2]\nb [3-4]\n")

    def test_xpath_cannot_load_another_document(self):
        # Nothing the helper does: this xq has no function that reads
        # a file, and the test is here to notice one that gains it.
        for query in ("document('%s')//secret" % self.outside,
                      "doc('%s')//secret" % self.outside,
                      "unparsed-text('%s')" % self.outside):
            with self.subTest(query=query):
                res = self.run_xpath(query)
                self.assertEqual(res.returncode, 1)
                self.assertEqual(res.stdout, b"")
                self.assertIn(b"unable to parse the XPath query",
                              res.stderr)

    def test_external_entity_is_not_read(self):
        # The document parses and the reference is reached, but it is
        # printed as written, not replaced with the file.
        data = (b'<!DOCTYPE r [<!ENTITY x SYSTEM "file://'
                + self.outside.encode() + b'">]><r><a>&x;</a></r>')
        res = self.run_xpath("//a", data=data)
        self.assertEqual(res.returncode, 0, res)
        self.assertEqual(res.stdout, b"&x;\n")
        res = self.run_xpath("-n", "/", data=data)
        self.assertEqual(res.returncode, 0, res)
        self.assertIn(b"&x;", res.stdout)
        self.assertNotIn(b"do not print", res.stdout)


if __name__ == "__main__":
    unittest.main()
