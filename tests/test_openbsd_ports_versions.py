"""Tests for scripts/openbsd-ports-versions, the OpenBSD ports lookup.

The version in an OpenBSD package name is PKGNAME's (or DISTNAME's,
or the GitHub tag's) trailing version, plus `pN` for a REVISION and
`vN` for an EPOCH; the last column lists the tracked ids named in the
port's patches/ on that branch.
"""

import os

from helpers import (FixtureRepo, TempDirTest, planted_repo, replaced_repo,
                     rows, run, script)

SCRIPT = script("openbsd-ports-versions")

IDS = ("# comment\n\nCVE-2026-6103\nCVE-2026-91765\nCVE-2026-99999\n"
       "GHSA-rgrp-mwpx-f6rm\n")
BRANCHES = "origin/master"

GITHUB_PORT = ("COMMENT =\t\tgeneric-purpose lossless compression\n\n"
               "GH_ACCOUNT =\t\tgoogle\nGH_PROJECT =\t\tzstd\n"
               "GH_TAGNAME =\t\tv1.2.1\n\nCATEGORIES =\t\tarchivers\n\n"
               ".include <bsd.port.mk>\n")

NODE_PORT = ("COMMENT =\t\tV8 JavaScript runtime\n\n"
             "NODE_VERSION =\t\tv24.22.1\nDISTNAME =\t\tnode-${NODE_VERSION}\n"
             "PKGNAME =\t\t${DISTNAME:S/v//g}\nEPOCH =\t\t\t0\n\n"
             ".include <bsd.port.mk>\n")

# x11/dbus: the package is the -main subpackage, with a name, an EPOCH
# and (on a release branch) a REVISION of its own.
MULTI_PORT = ("COMMENT-main =\t\tmessage bus system\n\n"
              "V =\t\t\t1.16.2\nDISTNAME =\t\tdbus-${V}\n"
              "EPOCH-main =\t\t0\n\n"
              "PKGNAME-main =\t\t${DISTNAME}\n"
              "PKGNAME-suid =\t\tdbus-daemon-launch-helper-${V}\n\n"
              "MULTI_PACKAGES =\t\t-main -suid\n\n"
              ".include <bsd.port.mk>\n")

PY_PORT = ("COMMENT =\t\tzstd bindings\n\nMODPY_DISTV=\t1.2.1\n"
           "DISTNAME=\tzstd-${MODPY_DISTV}\n"
           "PKGNAME=\tpy-zstd-${MODPY_DISTV}\n\n"
           ".include <bsd.port.mk>\n")


class OpenbsdPortsVersionsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.repo = FixtureRepo(os.path.join(self.tmp, "ports"))
        self.ids = os.path.join(self.tmp, "ids")
        with open(self.ids, "w") as f:
            f.write(IDS)

    def lookup(self, *args, ports="archivers/foo", branches=BRANCHES,
               fetched=0):
        if fetched is not None:
            self.repo.fetched(days_ago=fetched)
        return run([SCRIPT, "-b", branches, "-i", self.ids,
                    "-p", ports, "-r", self.repo.path] + list(args))

    def publish(self, files):
        sha = self.repo.commit(files)
        self.repo.publish("master", sha)
        self.repo.move_head_away()
        return sha

    def version(self, text):
        self.publish({"archivers/foo/Makefile": text})
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        return rows(result.stdout)[0][2]

    def test_unsafe_names_are_refused(self):
        for kind, kwargs in (
                ("branch", {"branches": "--output=x"}),
                ("branch", {"branches": "origin/../x"}),
                ("port", {"ports": "-x"}),
                ("port", {"ports": "archivers/../foo"}),
                ("port", {"ports": "archivers/foo;x"})):
            with self.subTest(**kwargs):
                result = self.lookup(**kwargs)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Invalid " + kind, result.stderr)

    def test_replaced_blob_does_not_run_textconv(self):
        sha = self.repo.commit({"archivers/foo/Makefile": GITHUB_PORT})
        marker = os.path.join(self.tmp, "pwned")
        evil = replaced_repo(
            os.path.join(self.tmp, "evil"), marker, self.repo.path,
            ["refs/remotes/origin/master"], sha, "archivers/foo/Makefile")
        result = self.lookup("-r", evil, fetched=None)
        self.assertFalse(os.path.exists(marker),
                         "the repository's textconv driver ran")
        # The real blob is read despite the replacement.
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/master", "archivers/foo", "1.2.1", "-")])

    def test_planted_repo_config_does_not_run(self):
        marker = os.path.join(self.tmp, "pwned")
        evil = planted_repo(
            os.path.join(self.tmp, "evil"), marker,
            refs=["refs/remotes/origin/master"])
        result = self.lookup("-r", evil, fetched=None)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(os.path.exists(marker),
                         "the repository's upload-pack ran")

    def test_rows_per_port(self):
        self.publish({
            "archivers/zstd/Makefile": GITHUB_PORT,
            "lang/node/Makefile": NODE_PORT,
            "archivers/py-zstd/Makefile": PY_PORT,
        })
        result = self.lookup(
            ports="archivers/zstd lang/node archivers/py-zstd")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/master", "archivers/zstd", "1.2.1", "-"),
            ("origin/master", "lang/node", "24.22.1v0", "-"),
            ("origin/master", "archivers/py-zstd", "1.2.1", "-"),
        ])

    def test_revision_and_epoch_suffixes(self):
        # OpenBSD appends p0 for an explicit REVISION of 0.
        self.assertEqual(self.version(PY_PORT + "REVISION =\t0\n"),
                         "1.2.1p0")
        self.assertEqual(self.version(PY_PORT + "REVISION =\t2\nEPOCH =\t1\n"),
                         "1.2.1p2v1")

    def test_multi_package_reads_main_subpackage(self):
        # bsd.port.mk builds FULLPKGNAME-main from PKGNAME-main,
        # REVISION-main and EPOCH-main.
        head, tail = MULTI_PORT.split(".include")
        for extra, want in (
                ("", "1.16.2v0"),
                ("REVISION-main =\t1\n", "1.16.2p1v0"),
                ("REVISION-main ?=\t1\n", "1.16.2p1v0"),
                # Another subpackage's variables are not the package's,
                # nor are those of a longer name.
                ("REVISION-suid =\t3\nEPOCH-suid =\t2\n", "1.16.2v0"),
                ("REVISION-mainx =\t3\nEPOCH-mainx =\t2\n"
                 "PKGNAME-mainx =\tfoo-9\n", "1.16.2v0"),
                # A port-wide value fills in where -main has none.
                ("REVISION =\t7\n", "1.16.2p7v0")):
            with self.subTest(extra=extra):
                self.assertEqual(
                    self.version(head + extra + ".include" + tail), want)

    def test_multi_package_falls_back_to_port_wide_values(self):
        # REVISION-main ?= ${REVISION}, EPOCH-main ?= ${EPOCH} and
        # PKGNAME-main ?= ${PKGNAME}.
        base = ("DISTNAME =\tfoo-1.0\nPKGNAME =\tbar-2.0\n"
                "MULTI_PACKAGES =\t-main -docs\n")
        for text, want in (
                (base, "2.0"),
                (base + "REVISION =\t2\nEPOCH =\t1\n", "2.0p2v1"),
                (base + "REVISION =\t2\nEPOCH =\t1\n"
                 "REVISION-main =\t4\nEPOCH-main =\t3\n", "2.0p4v3"),
                # Set but empty is not unset: ?= leaves it empty.
                (base + "REVISION =\t2\nEPOCH =\t1\n"
                 "REVISION-main =\nEPOCH-main =\n", "2.0"),
                (base + "PKGNAME-main =\tbaz-3.0\n", "3.0"),
                ("DISTNAME =\tfoo-1.0\nMULTI_PACKAGES =\t-main -docs\n",
                 "1.0"),
                ("PKGNAME-main =\tbaz-3.0\nMULTI_PACKAGES =\t-main\n",
                 "3.0"),
                ("GH_PROJECT =\tfoo\nGH_TAGNAME =\tv1.2.1\n"
                 "REVISION-main =\t1\nMULTI_PACKAGES =\t-main -docs\n",
                 "1.2.1p1"),
                # -main need not come first.
                ("DISTNAME =\tfoo-1.0\nREVISION-main =\t1\n"
                 "MULTI_PACKAGES =\t-docs -main\n", "1.0p1"),
                ("DISTNAME =\tfoo-1.0\nREVISION-main =\t1\n"
                 "MULTI_PACKAGES =\t-docs\t-main # all\n", "1.0p1")):
            with self.subTest(text=text):
                self.assertEqual(self.version(text), want)

    def test_subpackage_values_need_multi_packages(self):
        # Without MULTI_PACKAGES -- unset, empty, or the `-` that
        # bsd.port.mk defaults it to -- only the port-wide variables
        # are read.
        port = ("DISTNAME =\tfoo-1.0\nREVISION =\t1\n"
                "REVISION-main =\t5\nEPOCH-main =\t0\n"
                "PKGNAME-main =\tbar-2.0\n")
        for multi in ("", "MULTI_PACKAGES =\n", "MULTI_PACKAGES =\t-\n"):
            with self.subTest(multi=multi):
                self.assertEqual(self.version(port + multi), "1.0p1")

    def test_multi_package_unknown_shapes_print_question_mark(self):
        for text in (
                # No -main subpackage to report.
                "DISTNAME =\tfoo-1.0\nMULTI_PACKAGES =\t-lib -docs\n",
                "DISTNAME =\tfoo-1.0\nMULTI_PACKAGES =\t-mainx\n",
                # A list this cannot evaluate.
                "DISTNAME =\tfoo-1.0\nMULTI_PACKAGES +=\t-main\n",
                "DISTNAME =\tfoo-1.0\n.if ${MACHINE_ARCH} == amd64\n"
                "MULTI_PACKAGES =\t-main -docs\n.endif\n",
                MULTI_PORT + "REVISION-main =\t${R}\n",
                MULTI_PORT + ".if ${MACHINE_ARCH} == amd64\n"
                "EPOCH-main =\t1\n.endif\n",
                MULTI_PORT + "PKGNAME-main =\t${DISTNAME:C/d//}\n",
                # A FULLPKGNAME set outright replaces the name that
                # would be built, a shape not modelled.
                MULTI_PORT + "FULLPKGNAME-main =\tbar-2.0\n",
                "DISTNAME =\tfoo-1.0\nFULLPKGNAME =\tbar-2.0\n"):
            with self.subTest(text=text):
                self.assertEqual(self.version(text), "?")

    def test_substitution_first_match_or_global(self):
        # :S/old/new/ replaces the first match, /g every match.
        base = "DISTNAME =\tfoo-v1.0v\n"
        self.assertEqual(
            self.version(base + "PKGNAME =\t${DISTNAME:S/v//}\n"),
            "1.0v")
        self.assertEqual(
            self.version(base + "PKGNAME =\t${DISTNAME:S/v//g}\n"),
            "1.0")

    def test_version_is_first_numeric_part(self):
        # bsd.port.mk inserts pN after the first -digit part, so a
        # name with parts after the version is a shape not modelled.
        self.assertEqual(
            self.version("PKGNAME =\tfoo-bar-1.2\nREVISION =\t1\n"),
            "1.2p1")
        self.assertEqual(
            self.version("PKGNAME =\tfoo-1.2-gtk\nREVISION =\t1\n"), "?")
        self.assertEqual(self.version("PKGNAME =\tfoo-bar\n"), "?")

    def test_github_tag_prefixes(self):
        # Tags with no separator, or one other than "-", come out as
        # "?" unless the prefix is stripped: after "-" the version is
        # found either way.
        for tag, expected in (("v1.2.1", "1.2.1"), ("V1.2.1", "1.2.1"),
                              ("v.1.2.1", "1.2.1"),
                              ("release-1.2.1", "1.2.1"),
                              ("release1.2.1", "1.2.1"),
                              ("Release_1.2.1", "1.2.1"),
                              ("rel1.2.1", "1.2.1"),
                              ("Rel.1.2.1", "1.2.1"),
                              ("ver1.2.1", "1.2.1"),
                              ("ver_1.2.1", "1.2.1"),
                              ("1.2.1", "1.2.1")):
            with self.subTest(tag=tag):
                self.assertEqual(
                    self.version("GH_PROJECT =\tfoo\nGH_TAGNAME =\t%s\n"
                                 % tag),
                    expected)

    def test_malformed_substitution_is_unknown(self):
        self.assertEqual(
            self.version("DISTNAME =\tfoo-v1.0\n"
                         "PKGNAME =\t${DISTNAME:S/v/}\n"),
            "?")

    def test_distname_without_pkgname(self):
        self.assertEqual(
            self.version("V =\t\t1.2.0.2\nDISTNAME =\tzstandard-${V}\n"),
            "1.2.0.2")

    def test_last_assignment_wins(self):
        self.assertEqual(
            self.version("GH_PROJECT =\tfoo\nGH_TAGNAME =\tv1.2.0\n"
                         "GH_TAGNAME =\tv1.2.1\n"),
            "1.2.1")

    def test_unknown_shapes_print_question_mark(self):
        for text in (
                "PKGNAME =\t${DISTNAME:C/v//}\nDISTNAME =\tfoo-v1\n",
                "PKGNAME =\tfoo-${UNSET}\n",
                "DISTNAME =\tfoo-1.0\nREVISION =\t${R}\n",
                "DISTNAME =\tfoo-1.0\n.if ${MACHINE_ARCH} == amd64\n"
                "REVISION =\t1\n.endif\n"):
            with self.subTest(text=text):
                self.assertEqual(self.version(text), "?")

    def test_missing_version_fails(self):
        self.publish({"archivers/foo/Makefile": "COMMENT =\tnothing\n"})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no version", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_ids_are_read_from_patches(self):
        # A file named after a longer id, with that id in its body,
        # is no match for the shorter tracked id.
        self.publish({
            "archivers/foo/Makefile": GITHUB_PORT,
            "archivers/foo/patches/patch-c_dec_decode_c":
                "Fix CVE-2026-91765 (GHSA-rgrp-mwpx-f6rm).\n"
                "Index: c/dec/decode.c\n",
            "archivers/foo/patches/patch-CVE-2026-61030":
                "Unrelated CVE-2026-61030.\nIndex: y\n",
        })
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][3],
                         "CVE-2026-91765,GHSA-rgrp-mwpx-f6rm")

    def test_id_in_patch_file_name_counts(self):
        self.publish({
            "archivers/foo/Makefile": GITHUB_PORT,
            "archivers/foo/patches/patch-CVE-2026-6103": "Index: x\n",
        })
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][3], "CVE-2026-6103")

    def test_id_outside_patches_does_not_count(self):
        # Only patches/ decides; a Makefile comment or DESCR mention
        # is not a backport.
        self.publish({
            "archivers/foo/Makefile": GITHUB_PORT + "# see CVE-2026-91765\n",
            "archivers/foo/pkg/DESCR": "Fixes CVE-2026-6103.\n",
        })
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][3], "-")

    def test_unreadable_patch_fails(self):
        # git grep reports an unreadable file only on stderr, exiting
        # 1 as for "no match"; that must never read as "-".
        sha = self.publish({
            "archivers/foo/Makefile": GITHUB_PORT,
            "archivers/foo/patches/patch-a": "Fix CVE-2026-91765.\n",
        })
        self.repo.drop_blob(sha, "archivers/foo/patches/patch-a")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git grep failed", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_branch_fails(self):
        self.publish({"archivers/foo/Makefile": GITHUB_PORT})
        result = self.lookup(branches="origin/master origin/OPENBSD_8_0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("origin/OPENBSD_8_0", result.stderr)
        # Checked before any row prints: no partial listing.
        self.assertEqual(result.stdout, "")

    def test_missing_port_fails(self):
        self.publish({"archivers/bar/Makefile": GITHUB_PORT})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("archivers/foo", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_not_a_clone_fails(self):
        result = run([SCRIPT, "-b", BRANCHES, "-i", self.ids,
                      "-p", "archivers/foo",
                      "-r", os.path.join(self.tmp, "nowhere")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a git clone", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_ids_file_fails(self):
        self.publish({"archivers/foo/Makefile": GITHUB_PORT})
        result = self.lookup("-i", os.path.join(self.tmp, "none"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot read", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_empty_ids_file_fails(self):
        self.publish({"archivers/foo/Makefile": GITHUB_PORT})
        with open(self.ids, "w") as f:
            f.write("# nothing\n\n")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No ids", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_extra_argument_is_usage_error(self):
        result = run([SCRIPT, "-r", self.repo.path, "extra"])
        self.assertEqual(result.returncode, 2)
        self.assertIn("Usage:", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unreadable_makefile_fails(self):
        sha = self.publish({"archivers/foo/Makefile": GITHUB_PORT})
        self.repo.drop_blob(sha, "archivers/foo/Makefile")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_stale_clone_warns(self):
        self.publish({"archivers/foo/Makefile": GITHUB_PORT})
        result = self.lookup(fetched=2)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not fetched", result.stderr)
        result = self.lookup(fetched=0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("not fetched", result.stderr)

    def test_help(self):
        result = run([SCRIPT, "-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)
