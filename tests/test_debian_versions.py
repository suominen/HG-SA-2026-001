"""Tests for scripts/debian-versions, the Debian per-suite lookup.

Versions come from the security tracker's source-package page (one
long line; a `<suite> (security)` row where the security archive
differs), the tracked ids from the version's changelog on
tracker.debian.org, falling back to ftp-master's metadata.  A
loopback HTTP server stands in for the real servers: missing files
answer 404, as the real ones do.

The changelog file names are written out as the real servers name
them (checked against tracker.debian.org: `o/openssh/changelog-
110.0p1-7deb13u2` for `1:10.0p1-7+deb13u2`, `libx/libxml2/...`),
never computed with the script's own rule, so a wrong assumption
cannot pass on both sides.
"""

import os
import shutil
import unittest

from helpers import (BAD_URLS, FixtureServer, FixtureWeb, TempDirTest,
                     rows, run, script)

SCRIPT = script("debian-versions")
IDS = "# comment\nCVE-2026-6103\nCVE-2026-91765\nGHSA-rgrp-mwpx-f6rm\n"
HAVE_DPKG = shutil.which("dpkg") is not None


def source_page(src, versions):
    cells = "".join("<tr><td>%s</td><td>%s</td></tr>" % (suite, ver)
                    for suite, ver in versions)
    return (
        "<!DOCTYPE html><html><head><title>Information on source "
        "package %s</title></head><body><h2>Available versions</h2>"
        "<table><tr><th>Release</th><th>Version</th></tr>%s</table>"
        "<h2>Open issues</h2><table><tr><th>Bug</th></tr>"
        '<tr><td><a href="/tracker/CVE-2026-91765">CVE-2026-91765</a>'
        "</td><td>sid</td></tr></table></body></html>\n" % (src, cells))


def changelog(src, entries):
    out = []
    for version, dist, body in entries:
        out.append("%s (%s) %s; urgency=high\n\n" % (src, version, dist))
        out.extend("  %s\n" % line for line in body)
        out.append("\n -- Maintainer <m@example.invalid>  "
                   "Mon, 10 Aug 2026 18:44:03 +0200\n\n")
    return "".join(out)


class DebianVersionsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.web = FixtureWeb(os.path.join(self.tmp, "web"))
        self.server = FixtureServer(self.web)
        self.addCleanup(self.server.close)
        self.ids = os.path.join(self.tmp, "ids")
        with open(self.ids, "w") as f:
            f.write(IDS)

    def source(self, src, versions):
        self.web.put("security-tracker/tracker/source-package/" + src,
                     source_page(src, versions))

    def pts(self, path, src, entries):
        self.web.put("pts/media/packages/" + path, changelog(src, entries))

    def lookup(self, *args, sources="foo", suites="sid trixie bookworm"):
        # cwd is the test's own directory, so anything a command run
        # by the script creates stays there.
        return run([
            SCRIPT,
            "-F", self.server.url("ftp"),
            "-S", self.server.url("security-tracker"),
            "-T", self.server.url("pts"),
            "-i", self.ids,
            "-p", sources,
            "-s", suites,
        ] + list(args), cwd=self.tmp)

    def seed(self):
        self.source("foo", [("bookworm", "1.2-1~deb12u1"),
                            ("bookworm (security)", "1.2-1~deb12u2"),
                            ("trixie", "1.4+dfsg-1"),
                            ("sid", "1.5-1")])
        self.pts("f/foo/changelog-1.2-1deb12u2", "foo", [
            ("1.2-1~deb12u2", "bookworm-security",
             ["* Fix CVE-2026-91765 (GHSA-rgrp-mwpx-f6rm).",
              # A longer id sharing a tracked prefix: not a match.
              "* Unrelated CVE-2026-61030."]),
        ])
        self.pts("f/foo/changelog-1.4dfsg-1", "foo", [
            ("1.4+dfsg-1", "unstable", ["* New upstream release."]),
        ])
        self.pts("f/foo/changelog-1.5-1", "foo", [
            ("1.5-1", "unstable",
             ["* New upstream release, fixing CVE-2026-6103."]),
        ])

    def test_non_loopback_urls_are_refused(self):
        self.seed()
        for opt in ("-F", "-S", "-T"):
            for url in BAD_URLS:
                with self.subTest(opt=opt, url=url):
                    result = self.lookup(opt, url)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Invalid base URL", result.stderr)

    def test_suite_sed_payload_does_not_run(self):
        # A suite name once reached `sed -n "s/^${label}${TAB}//p"`;
        # this one closes that s command and runs `touch pwned` via
        # GNU sed's e flag.
        self.seed()
        result = self.lookup(suites="x//;s,.*,touch${IFS}pwned,e;s/x")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "pwned")),
                         "the sed payload ran")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Invalid suite", result.stderr)

    def test_unsafe_names_are_refused(self):
        self.seed()
        for kind, kwargs in (
                ("suite", {"suites": "-x"}),
                ("suite", {"suites": "a/b"}),
                ("suite", {"suites": "a..b"}),
                ("source", {"sources": "-x"}),
                ("source", {"sources": "../x"}),
                ("source", {"sources": "a/b"}),
                ("source", {"sources": "x;y"})):
            with self.subTest(**kwargs):
                result = self.lookup(**kwargs)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Invalid " + kind, result.stderr)

    @unittest.skipUnless(HAVE_DPKG, "needs dpkg --compare-versions")
    def test_rows(self):
        self.seed()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("sid", "foo", "1.5-1", "1.5", "CVE-2026-6103"),
            ("trixie", "foo", "1.4+dfsg-1", "1.4+dfsg", "-"),
            ("bookworm-security", "foo", "1.2-1~deb12u2", "1.2",
             "CVE-2026-91765,GHSA-rgrp-mwpx-f6rm"),
        ])

    @unittest.skipUnless(HAVE_DPKG, "needs dpkg --compare-versions")
    def test_newer_plain_suite_row_wins(self):
        # A point release can leave the main archive ahead.
        self.seed()
        self.source("foo", [("bookworm", "1.2-1~deb12u3"),
                            ("bookworm (security)", "1.2-1~deb12u2")])
        self.pts("f/foo/changelog-1.2-1deb12u3", "foo", [
            ("1.2-1~deb12u3", "bookworm", ["* Rebuild."]),
        ])
        out = rows(self.lookup(suites="bookworm").stdout)
        self.assertEqual(out[0][:3], ("bookworm", "foo", "1.2-1~deb12u3"))

    def test_equal_versions_take_the_security_label(self):
        self.seed()
        self.source("foo", [("bookworm", "1.2-1~deb12u2"),
                            ("bookworm (security)", "1.2-1~deb12u2")])
        out = rows(self.lookup(suites="bookworm").stdout)
        self.assertEqual(out[0][0], "bookworm-security")

    def test_security_only_row(self):
        self.seed()
        self.source("foo", [("sid", "1.5-1"),
                            ("bookworm (security)", "1.2-1~deb12u2")])
        out = rows(self.lookup(suites="sid bookworm").stdout)
        self.assertEqual(out[1][:3], ("bookworm-security", "foo",
                                      "1.2-1~deb12u2"))

    def test_epoch_security_upload(self):
        # tracker.debian.org keeps the epoch's digits; ftp-master has
        # no security-archive changelogs, so only the PTS name works.
        self.source("openssh", [("trixie", "1:10.0p1-7"),
                                ("trixie (security)",
                                 "1:10.0p1-7+deb13u2")])
        self.pts("o/openssh/changelog-110.0p1-7deb13u2", "openssh", [
            ("1:10.0p1-7+deb13u2", "trixie-security",
             ["* Fix CVE-2026-6103."]),
        ])
        if HAVE_DPKG:
            result = self.lookup(sources="openssh", suites="trixie")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(rows(result.stdout), [
                ("trixie-security", "openssh", "1:10.0p1-7+deb13u2",
                 "10.0p1", "CVE-2026-6103")])

    def test_lib_source_pool_prefix(self):
        self.source("libxml2", [("bookworm (security)",
                                 "2.9.14+dfsg-1.3~deb12u6")])
        self.pts("libx/libxml2/changelog-2.9.14dfsg-1.3deb12u6", "libxml2", [
            ("2.9.14+dfsg-1.3~deb12u6", "bookworm-security",
             ["* Fix CVE-2026-91765."]),
        ])
        out = rows(self.lookup(sources="libxml2", suites="bookworm").stdout)
        self.assertEqual(out, [("bookworm-security", "libxml2",
                                "2.9.14+dfsg-1.3~deb12u6", "2.9.14+dfsg",
                                "CVE-2026-91765")])

    def test_missing_suite_is_absent(self):
        self.seed()
        self.source("bar", [("sid", "2.0-1"), ("forky", "2.0-1")])
        self.pts("b/bar/changelog-2.0-1", "bar", [
            ("2.0-1", "unstable", ["* Upload."])])
        out = rows(self.lookup(sources="foo bar", suites="forky").stdout)
        self.assertEqual(out, [("forky", "foo", "-", "-", "absent"),
                               ("forky", "bar", "2.0-1", "2.0", "-")])

    def test_suite_no_source_carries_fails(self):
        # A misspelt or retired suite, not "not shipped".
        self.seed()
        result = self.lookup(suites="sid trixe")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("trixe", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_ftp_master_changelog_fallback(self):
        # ftp-master drops the epoch and keeps ~ and +.
        self.source("bar", [("sid", "2:3.0+ds-2")])
        self.web.put("ftp/changelogs/main/b/bar/bar_3.0+ds-2_changelog",
                     changelog("bar", [("2:3.0+ds-2", "unstable",
                                        ["* Fix CVE-2026-91765."])]))
        out = rows(self.lookup(sources="bar", suites="sid").stdout)
        self.assertEqual(out, [("sid", "bar", "2:3.0+ds-2", "3.0+ds",
                                "CVE-2026-91765")])

    def test_unreadable_changelog_is_unknown(self):
        self.seed()
        os.unlink(os.path.join(self.web.path,
                               "pts/media/packages/f/foo/changelog-1.5-1"))
        result = self.lookup(suites="sid")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][4], "?")
        self.assertIn("changelog", result.stderr)

    def test_source_without_page_fails(self):
        self.seed()
        result = self.lookup(sources="foo nope")
        self.assertEqual(result.returncode, 1)
        self.assertIn("nope", result.stderr)

    def test_http_errors_fail(self):
        for code in (500, 403, 410):
            with self.subTest(code=code):
                self.seed()
                self.server.fail.clear()
                self.server.fail_with(
                    "/pts/media/packages/f/foo/changelog-1.5-1", code)
                result = self.lookup(suites="sid")
                self.assertEqual(result.returncode, 1)
                self.assertIn("Cannot fetch", result.stderr)

    def test_unreachable_server_fails(self):
        result = run([SCRIPT, "-i", self.ids, "-p", "foo",
                      "-S", "http://127.0.0.1:9"])
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot fetch", result.stderr)

    def test_unparseable_page_fails(self):
        self.seed()
        self.web.put("security-tracker/tracker/source-package/foo",
                     "<html><body><p>Redesigned</p></body></html>\n")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("foo", result.stderr)

    def test_duplicate_suite_row_fails(self):
        self.seed()
        self.source("foo", [("sid", "1.5-1"), ("sid", "1.6-1")])
        result = self.lookup(suites="sid")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sid", result.stderr)

    def test_curl_is_bounded_by_timeouts(self):
        with open(SCRIPT) as f:
            text = f.read()
        self.assertIn("--max-time", text)
        self.assertIn("--connect-timeout", text)

    def test_help(self):
        result = run([SCRIPT, "-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)

    def test_extra_argument_is_a_usage_error(self):
        self.assertEqual(run([SCRIPT, "extra"]).returncode, 2)
