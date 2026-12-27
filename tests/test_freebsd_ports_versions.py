"""Tests for scripts/freebsd-ports-versions, the FreeBSD ports lookup.

The version a FreeBSD host prints (`pkg info`) is PORTVERSION, or the
version derived from DISTVERSION, with `_N` for a PORTREVISION and
`,N` for a PORTEPOCH; the last column lists the tracked ids named in
the port's directory on that branch.
"""

import os

from helpers import (GIT_ENV, FixtureRepo, TempDirTest, planted_repo,
                     replaced_repo, rows, run, script)

SCRIPT = script("freebsd-ports-versions")

IDS = ("# comment\n\nCVE-2026-6103\nCVE-2026-91765\nCVE-2026-99999\n"
       "GHSA-rgrp-mwpx-f6rm\n")
BRANCHES = "origin/main origin/2026Q4"


def makefile(portname="foo", distversion=None, portversion=None,
             portrevision=None, portepoch=None, extra=""):
    text = "PORTNAME=\t%s\n" % portname
    if distversion is not None:
        text += "DISTVERSIONPREFIX=\tv\nDISTVERSION=\t%s\n" % distversion
    if portversion is not None:
        text += "PORTVERSION=\t%s\n" % portversion
    if portrevision is not None:
        text += "PORTREVISION=\t%s\n" % portrevision
    if portepoch is not None:
        text += "PORTEPOCH=\t%s\n" % portepoch
    text += "CATEGORIES=\tarchivers\n" + extra
    return text + "\n.include <bsd.port.mk>\n"


class FreebsdPortsVersionsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.repo = FixtureRepo(os.path.join(self.tmp, "ports"))
        self.ids = os.path.join(self.tmp, "ids")
        with open(self.ids, "w") as f:
            f.write(IDS)

    def lookup(self, *args, ports="archivers/foo", branches=BRANCHES,
               fetched=0, env=GIT_ENV):
        if fetched is not None:
            self.repo.fetched(days_ago=fetched)
        return run([SCRIPT, "-b", branches, "-i", self.ids,
                    "-p", ports, "-r", self.repo.path] + list(args),
                   env=env)

    def publish_both(self, files):
        sha = self.repo.commit(files)
        self.repo.publish("main", sha)
        self.repo.publish("2026Q4", sha)
        self.repo.move_head_away()
        return sha

    def version(self, **kwargs):
        self.publish_both({"archivers/foo/Makefile": makefile(**kwargs)})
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
        sha = self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        marker = os.path.join(self.tmp, "pwned")
        evil = replaced_repo(
            os.path.join(self.tmp, "evil"), marker, self.repo.path,
            ["refs/remotes/" + b for b in BRANCHES.split()], sha,
            "archivers/foo/Makefile")
        result = self.lookup("-r", evil, fetched=None)
        self.assertFalse(os.path.exists(marker),
                         "the repository's textconv driver ran")
        # The real blob is read despite the replacement.
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            (b, "archivers/foo", "1.2.1", "-") for b in BRANCHES.split()])

    def test_planted_repo_config_does_not_run(self):
        marker = os.path.join(self.tmp, "pwned")
        evil = planted_repo(
            os.path.join(self.tmp, "evil"), marker,
            refs=["refs/remotes/" + b for b in BRANCHES.split()])
        result = self.lookup("-r", evil, fetched=None)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(os.path.exists(marker),
                         "the repository's upload-pack ran")

    def test_version_per_branch(self):
        self.repo.publish("main", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1",
                                                portepoch="1")}))
        self.repo.publish("2026Q4", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0",
                                                portepoch="1")}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/main", "archivers/foo", "1.2.1,1", "-"),
            ("origin/2026Q4", "archivers/foo", "1.2.0,1", "-"),
        ])

    def test_portrevision_and_epoch_suffixes(self):
        self.assertEqual(self.version(distversion="1.2.1", portrevision="2",
                                      portepoch="1"), "1.2.1_2,1")
        self.assertEqual(self.version(distversion="1.2.1", portrevision="0"),
                         "1.2.1")
        self.assertEqual(self.version(distversion="1.2.1", portepoch="0"),
                         "1.2.1")
        self.assertEqual(self.version(portversion="0.21.0", portrevision="1"),
                         "0.21.0_1")

    def test_portversion_from_included_makefile(self):
        # www/node24's shape: PORTVERSION comes from Makefile.version.
        self.publish_both({
            "www/node24/Makefile": (
                "PORTNAME=\tnode\nPORTVERSION=\t${NODEJS_PORTVERSION}\n"
                "DISTVERSIONPREFIX=\tv\nCATEGORIES=\twww\n\n"
                ".include \"Makefile.version\"\n"
                ".include <bsd.port.options.mk>\n"
                ".include <bsd.port.mk>\n"),
            "www/node24/Makefile.version": "NODEJS_PORTVERSION=\t24.22.1\n",
        })
        result = self.lookup(ports="www/node24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][2], "24.22.1")

    def test_curdir_include_is_resolved(self):
        self.publish_both({
            "www/node24/Makefile": (
                "PORTNAME=\tnode\nPORTVERSION=\t${NODEJS_PORTVERSION}\n"
                ".include \"${.CURDIR}/Makefile.version\"\n"
                ".include <bsd.port.mk>\n"),
            "www/node24/Makefile.version": "NODEJS_PORTVERSION=\t24.22.1\n",
        })
        result = self.lookup(ports="www/node24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][2], "24.22.1")

    def test_last_assignment_wins(self):
        self.assertEqual(
            self.version(distversion="1.2.0",
                         extra="DISTVERSION=\t1.2.1\n"),
            "1.2.1")

    def test_distversion_is_rewritten_as_bsd_port_mk_does(self):
        # PORTVERSION=${DISTVERSION:tl:C/([a-z])[a-z]+/\1/g
        #   :C/([0-9])([a-z])/\1.\2/g:C/:(.)/\1/g:C/[^a-z0-9+]+/./g}
        for distversion, want in (
                ("8.6.0RC3", "8.6.0.r3"),
                ("8.6.0alpha1", "8.6.0.a1"),
                ("8.6.0beta12", "8.6.0.b12"),
                ("1.0-rc1", "1.0.r1"),
                ("1.0_2", "1.0.2"),
                ("1.0b2", "1.0.b2")):
            with self.subTest(distversion=distversion):
                self.assertEqual(self.version(distversion=distversion), want)
        self.assertEqual(
            self.version(distversion="8.6.0RC3", portrevision="1"),
            "8.6.0.r3_1")

    def test_portversion_is_not_rewritten(self):
        self.assertEqual(self.version(portversion="1.0rc1"), "1.0rc1")

    def test_unknown_shapes_print_question_mark(self):
        for kwargs in (
                {"distversion": "abc"},
                {"distversion": "1.0:2"},
                {"distversion": "1.0+git2"},
                {"portversion": "${UNSET_VARIABLE}"},
                {"distversion": "1.2.1", "portrevision": "${REV}"},
                {"distversion": "1.2.1",
                 "extra": ".if ${ARCH} == amd64\nPORTREVISION=\t1\n.endif\n"}):
            with self.subTest(**kwargs):
                self.assertEqual(self.version(**kwargs), "?")

    def test_missing_version_fails(self):
        self.publish_both({"archivers/foo/Makefile": makefile()})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No PORTVERSION or DISTVERSION", result.stderr)
        self.assertEqual(result.stdout, "")

    def node_makefile(self, include):
        return ("PORTNAME=\tnode\nPORTVERSION=\t${NODEJS_PORTVERSION}\n"
                "DISTVERSIONPREFIX=\tv\nCATEGORIES=\twww\n\n"
                + include + "\n.include <bsd.port.mk>\n")

    def test_unresolvable_include_prints_question_mark(self):
        # A quoted include this script cannot follow may set the
        # version behind its back: unknown, never a guess.
        for include in ('.include "${MASTERDIR}/Makefile.common"',
                        '.include "../node22/Makefile.version"'):
            with self.subTest(include=include):
                self.publish_both({
                    "www/node24/Makefile": self.node_makefile(include),
                    "www/node24/Makefile.version":
                        "NODEJS_PORTVERSION=\t24.22.1\n",
                    "www/node22/Makefile.version":
                        "NODEJS_PORTVERSION=\t22.23.4\n",
                })
                result = self.lookup(ports="www/node24")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(rows(result.stdout)[0][2], "?")

    def test_unresolvable_include_hides_a_readable_version(self):
        # The Makefile's own version reads fine, but the include that
        # cannot be followed may override it: still unknown.
        for include in ('.include "${MASTERDIR}/Makefile.common"',
                        '.include "../node22/Makefile.version"'):
            with self.subTest(include=include):
                self.publish_both({
                    "www/node24/Makefile":
                        "PORTNAME=\tnode\nDISTVERSION=\t24.22.1\n"
                        "CATEGORIES=\twww\n\n" + include
                        + "\n.include <bsd.port.mk>\n",
                    "www/node22/Makefile.version":
                        "DISTVERSION=\t22.23.4\n",
                })
                result = self.lookup(ports="www/node24")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(rows(result.stdout)[0][2], "?")

    def test_nested_include_is_not_followed(self):
        # One level deep: an include inside Makefile.version could set
        # the version behind the script's back, so it is unknown.
        self.publish_both({
            "www/node24/Makefile": self.node_makefile(
                '.include "Makefile.version"'),
            "www/node24/Makefile.version":
                'NODEJS_PORTVERSION=\t24.22.1\n.include "Makefile.local"\n',
            "www/node24/Makefile.local": "NODEJS_PORTVERSION=\t24.22.0\n",
        })
        result = self.lookup(ports="www/node24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][2], "?")

    def test_included_file_without_trailing_newline(self):
        self.publish_both({
            "www/node24/Makefile": self.node_makefile(
                '.include "Makefile.version"'),
            "www/node24/Makefile.version": "NODEJS_PORTVERSION=\t24.22.1",
        })
        result = self.lookup(ports="www/node24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][2], "24.22.1")

    def test_optional_include_of_missing_file_reads_nothing(self):
        self.publish_both({
            "www/node24/Makefile": self.node_makefile(
                '.sinclude "Makefile.local"\n'
                '.include "Makefile.version"'),
            "www/node24/Makefile.version": "NODEJS_PORTVERSION=\t24.22.1\n",
        })
        result = self.lookup(ports="www/node24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][2], "24.22.1")

    def test_plain_include_of_missing_file_fails(self):
        self.publish_both({
            "www/node24/Makefile": self.node_makefile(
                '.include "Makefile.version"'),
        })
        result = self.lookup(ports="www/node24")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No www/node24/Makefile.version", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_ids_are_read_per_branch(self):
        self.repo.publish("main", self.repo.commit({
            "archivers/foo/Makefile": makefile(distversion="1.2.1"),
            "archivers/foo/files/patch-CVE-2026-61030":
                "Unrelated CVE-2026-61030.\n--- a\n+++ b\n",
        }))
        self.repo.publish("2026Q4", self.repo.commit({
            "archivers/foo/Makefile": makefile(distversion="1.2.0",
                                               portrevision="1"),
            "archivers/foo/files/patch-c_dec_decode.c":
                "Fix CVE-2026-91765 (GHSA-rgrp-mwpx-f6rm).\n--- a\n+++ b\n",
            "archivers/foo/files/patch-CVE-2026-6103": "--- a\n+++ b\n",
        }))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/main", "archivers/foo", "1.2.1", "-"),
            ("origin/2026Q4", "archivers/foo", "1.2.0_1",
             "CVE-2026-6103,CVE-2026-91765,GHSA-rgrp-mwpx-f6rm"),
        ])

    def test_id_in_makefile_counts(self):
        self.publish_both({"archivers/foo/Makefile": makefile(
            distversion="1.2.1",
            extra="# backport for CVE-2026-91765\n")})
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][3], "CVE-2026-91765")

    def test_quarterly_branch_not_cut_yet_prints_absent(self):
        self.repo.publish("main", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        self.repo.publish("2026Q3", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0")}))
        self.repo.move_head_away()
        result = self.lookup(branches="origin/main origin/2027Q1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/main", "archivers/foo", "1.2.1", "-"),
            ("origin/2027Q1", "archivers/foo", "-", "absent"),
        ])

    def test_missing_older_quarterly_branch_fails(self):
        self.repo.publish("main", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        self.repo.publish("2027Q1", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0")}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("2026Q4", result.stderr)
        # Checked before any row prints: no partial listing.
        self.assertEqual(result.stdout, "")

    def test_newest_quarterly_branch_decides(self):
        # The real clone has every quarterly branch since 2014Q1.
        self.repo.publish("main", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        old = self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0")})
        for name in ("2026Q2", "2026Q3", "2027Q1"):
            self.repo.publish(name, old)
        self.repo.move_head_away()
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("2027Q1", result.stderr)
        result = self.lookup(branches="origin/2027Q2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/2027Q2", "archivers/foo", "-", "absent")])

    def test_newer_unlisted_quarterly_branch_is_read(self):
        # FreeBSD cut a branch since the list was last edited.
        self.repo.publish("main", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        old = self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0")})
        self.repo.publish("2026Q3", old)
        self.repo.publish("2026Q4", old)
        self.repo.publish("2027Q1", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1",
                                                portrevision=1)}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/main", "archivers/foo", "1.2.1", "-"),
            ("origin/2026Q4", "archivers/foo", "1.2.0", "-"),
            ("origin/2027Q1", "archivers/foo", "1.2.1_1", "-"),
        ])
        self.assertIn("warning: origin/2027Q1", result.stderr)
        self.assertNotIn("2026Q3", result.stderr)

    def test_every_newer_unlisted_quarterly_branch_is_read(self):
        # Two cuts went by: both are read, the newest first.
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2027Q1", sha)
        self.repo.publish("2027Q2", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/main", "origin/2026Q4", "origin/2027Q2", "origin/2027Q1"])
        self.assertIn("warning: origin/2027Q2", result.stderr)
        self.assertIn("warning: origin/2027Q1", result.stderr)

    def test_listed_newest_quarterly_branch_draws_no_warning(self):
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2026Q3", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(rows(result.stdout)), 2)
        self.assertEqual(result.stderr, "")

    def test_no_quarterly_listed_reads_no_quarterly(self):
        # A list without a quarterly branch asks for none.
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2027Q1", sha)
        for branches in ("origin/main", sha):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)], [branches])
            self.assertEqual(result.stderr, "")

    def test_two_listed_quarterly_branches_add_nothing(self):
        # The list after a cut: the new branch and the one it
        # superseded, in either order.
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2027Q1", sha)
        for branches in ("origin/main origin/2027Q1 origin/2026Q4",
                         "origin/main origin/2026Q4 origin/2027Q1"):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)],
                             branches.split())
            self.assertEqual(result.stderr, "")
        # A third, newer than both, is the only one added.
        self.repo.publish("2027Q2", sha)
        for branches in ("origin/main origin/2027Q1 origin/2026Q4",
                         "origin/main origin/2026Q4 origin/2027Q1"):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)],
                             branches.split() + ["origin/2027Q2"])
            self.assertEqual(result.stderr.count("warning:"), 1)

    def test_branch_listed_ahead_of_its_cut_adds_nothing(self):
        self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        result = self.lookup(
            branches="origin/main origin/2027Q1 origin/2026Q4")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/main", "origin/2027Q1", "origin/2026Q4"])
        self.assertEqual(rows(result.stdout)[1][2:], ("-", "absent"))
        self.assertEqual(result.stderr, "")

    def test_only_a_quarterly_name_is_a_new_quarterly_branch(self):
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2027Q1-wip", sha)
        self.repo.publish("9999-branch", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/main", "origin/2026Q4"])
        self.assertEqual(result.stderr, "")

    def test_local_branch_of_the_same_name_does_not_hide_it(self):
        # refs/heads/origin/2027Q1 makes git print the remote ref's
        # short name as remotes/origin/2027Q1. The new branch must
        # not drop out of the run in silence: the name is ambiguous,
        # and the run fails on it as it would for a listed branch.
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.publish("2027Q1", sha)
        self.repo.git("update-ref", "refs/heads/origin/2027Q1", sha)
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("warning: origin/2027Q1 is newer", result.stderr)
        self.assertIn("ambiguous", result.stderr)

    def test_unlisted_branch_without_the_ports_is_absent(self):
        # A port only the listed quarterly branch has (a series that
        # left main) must not fail the run once the next one is cut.
        sha = self.repo.commit(
            {"archivers/bar/Makefile": makefile("bar", "2.0")})
        self.repo.publish("main", sha)
        self.repo.publish("2027Q1", sha)
        self.repo.publish("2026Q4", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.0")}))
        self.repo.move_head_away()
        result = self.lookup(branches="origin/2026Q4")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/2026Q4", "archivers/foo", "1.2.0", "-"),
            ("origin/2027Q1", "archivers/foo", "-", "absent"),
        ])

    def test_id_in_a_sibling_port_does_not_count(self):
        # lang/php85-extensions sits beside lang/php85.
        self.publish_both({
            "archivers/foo/Makefile": makefile(distversion="1.2.1"),
            "archivers/foo-extensions/files/patch-a":
                "Fix CVE-2026-91765.\n"})
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[0][3], "-")

    def test_assignments_it_cannot_evaluate_are_unknown(self):
        for extra in ("PORTREVISION+=\t1\n",
                      "R=\t1\nPORTREVISION:=\t${R}\n",
                      ".for i in 1 2\nPORTREVISION=\t${i}\n.endfor\n",
                      # Expands to itself for ever.
                      "V=\t${V}\nPORTREVISION=\t${V}\n"):
            with self.subTest(extra=extra):
                self.assertEqual(
                    self.version(distversion="1.2.1", extra=extra), "?")

    def test_default_assignment_yields_to_an_earlier_one(self):
        self.assertEqual(
            self.version(distversion="1.2.1", portrevision="2",
                         extra="PORTREVISION?=\t1\n"), "1.2.1_2")
        self.assertEqual(
            self.version(distversion="1.2.1",
                         extra="PORTREVISION?=\t1 # rebuild\n"), "1.2.1_1")

    def test_every_letter_group_is_rewritten(self):
        for distversion, want in (("1.0alpha2beta3", "1.0.a2.b3"),
                                  ("1.0-_1", "1.0.1")):
            with self.subTest(distversion=distversion):
                self.assertEqual(self.version(distversion=distversion),
                                 want)

    def test_unreadable_include_fails(self):
        sha = self.publish_both({
            "www/node24/Makefile": self.node_makefile(
                '.include "Makefile.version"'),
            "www/node24/Makefile.version": "NODEJS_PORTVERSION=\t24.22.1\n",
        })
        self.repo.drop_blob(sha, "www/node24/Makefile.version")
        result = self.lookup(ports="www/node24")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Makefile.version", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_temporary_files_are_removed(self):
        # After a good run and after one that dies with files written.
        sha = self.publish_both({
            "archivers/foo/Makefile": makefile(distversion="1.2.1"),
            "archivers/foo/files/patch-a": "Build fix.\n",
        })
        tmpdir = os.path.join(self.tmp, "tmpdir")
        os.mkdir(tmpdir)
        env = dict(GIT_ENV, TMPDIR=tmpdir)
        self.assertEqual(self.lookup(env=env).returncode, 0)
        self.assertEqual(os.listdir(tmpdir), [])
        self.repo.drop_blob(sha, "archivers/foo/files/patch-a")
        self.assertNotEqual(self.lookup(env=env).returncode, 0)
        self.assertEqual(os.listdir(tmpdir), [])

    def test_misspelt_branch_fails(self):
        self.publish_both({"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        result = self.lookup(branches="origin/main origin/2026q4")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("origin/2026q4", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_main_fails(self):
        self.repo.publish("2026Q4", self.repo.commit(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("origin/main", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_port_gone_from_a_branch_is_absent(self):
        # PHP branches are removed at their end of life; the other
        # ports' rows must still print.
        self.repo.publish("main", self.repo.commit({
            "archivers/bar/Makefile": makefile("bar", "1.2.1")}))
        self.repo.publish("2026Q4", self.repo.commit({
            "archivers/foo/Makefile": makefile(distversion="1.2.1")}))
        self.repo.move_head_away()
        result = self.lookup(ports="archivers/foo archivers/bar")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/main", "archivers/foo", "-", "absent"),
            ("origin/main", "archivers/bar", "1.2.1", "-"),
            ("origin/2026Q4", "archivers/foo", "1.2.1", "-"),
            ("origin/2026Q4", "archivers/bar", "1.2.1", "-")])

    def test_unreadable_tree_is_not_absent(self):
        sha = self.publish_both({"archivers/foo/Makefile": makefile(distversion="1.2.1"),
                           "archivers/bar/Makefile": makefile("bar", "2.0")})
        self.repo.drop_blob(sha, "archivers/foo")
        result = self.lookup(ports="archivers/bar archivers/foo")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot list archivers/foo", result.stderr)
        self.assertNotIn("absent", result.stdout)

    def test_empty_lists_fail(self):
        for kwargs in ({"branches": ""}, {"branches": " "},
                       {"branches": " \t "}, {"ports": ""},
                       {"ports": " "}, {"ports": " \t "}):
            with self.subTest(**kwargs):
                result = self.lookup(**kwargs)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("to read", result.stderr)

    def test_missing_port_fails(self):
        self.publish_both({"archivers/bar/Makefile": makefile("bar", "2.0")})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("archivers/foo", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unreadable_patch_fails(self):
        # git grep reports an unreadable file only on stderr, exiting
        # 1 as for "no match"; that must never read as "-".
        sha = self.publish_both({
            "archivers/foo/Makefile": makefile(distversion="1.2.1"),
            "archivers/foo/files/patch-a": "Fix CVE-2026-91765.\n",
        })
        self.repo.drop_blob(sha, "archivers/foo/files/patch-a")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git grep failed", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_not_a_clone_fails(self):
        result = run([SCRIPT, "-b", BRANCHES, "-i", self.ids,
                      "-p", "archivers/foo",
                      "-r", os.path.join(self.tmp, "nowhere")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a git clone", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_ids_file_fails(self):
        self.publish_both({"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        result = self.lookup("-i", os.path.join(self.tmp, "none"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot read", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_empty_ids_file_fails(self):
        self.publish_both({"archivers/foo/Makefile": makefile(distversion="1.2.1")})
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
        sha = self.publish_both(
            {"archivers/foo/Makefile": makefile(distversion="1.2.1")})
        self.repo.drop_blob(sha, "archivers/foo/Makefile")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_stale_clone_warns(self):
        self.publish_both({"archivers/foo/Makefile": makefile(distversion="1.2.1")})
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
