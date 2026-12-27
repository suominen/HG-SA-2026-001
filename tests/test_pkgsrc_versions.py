"""Tests for scripts/pkgsrc-versions, the pkgsrc package lookup.

The identifier a host prints (`pkg_info -e`) is DISTNAME, or PKGNAME
where the Makefile overrides it, plus nbN for a set PKGREVISION; the
last column lists the tracked ids named in the package's patches/ on
that branch.
"""

import os

from helpers import (FixtureRepo, TempDirTest, planted_repo, replaced_repo,
                     rows, run, script)

SCRIPT = script("pkgsrc-versions")

IDS = ("# comment\n\nCVE-2026-6103\nCVE-2026-91765\nCVE-2026-99999\n"
       "GHSA-rgrp-mwpx-f6rm\n")
BRANCHES = "origin/trunk origin/pkgsrc-2026Q3"


def makefile(distname, pkgname=None, pkgrevision=None, extra=""):
    text = "# $NetBSD$\n\nDISTNAME=\t%s\n" % distname
    if pkgname is not None:
        text += "PKGNAME=\t%s\n" % pkgname
    if pkgrevision is not None:
        text += "PKGREVISION=\t%s\n" % pkgrevision
    return text + "CATEGORIES=\tnet\n" + extra


class PkgsrcVersionsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.repo = FixtureRepo(os.path.join(self.tmp, "pkgsrc"))
        self.ids = os.path.join(self.tmp, "ids")
        with open(self.ids, "w") as f:
            f.write(IDS)

    def lookup(self, *args, packages="net/foo", branches=BRANCHES,
               fetched=0):
        if fetched is not None:
            self.repo.fetched(days_ago=fetched)
        return run([SCRIPT, "-b", branches, "-i", self.ids,
                    "-p", packages, "-r", self.repo.path] + list(args))

    def publish_both(self, files):
        sha = self.repo.commit(files)
        self.repo.publish("trunk", sha)
        self.repo.publish("pkgsrc-2026Q3", sha)
        self.repo.move_head_away()
        return sha

    def identifier(self, distname, **kwargs):
        self.publish_both({"net/foo/Makefile": makefile(distname,
                                                        **kwargs)})
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        return rows(result.stdout)[0][2]

    def test_unsafe_names_are_refused(self):
        for kind, kwargs in (
                ("branch", {"branches": "--output=x"}),
                ("branch", {"branches": "origin/../x"}),
                ("branch", {"branches": "/origin/trunk"}),
                ("package", {"packages": "-x"}),
                ("package", {"packages": "/net/foo"}),
                ("package", {"packages": "net/../foo"}),
                ("package", {"packages": "net/foo;x"})):
            with self.subTest(**kwargs):
                result = self.lookup(**kwargs)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Invalid " + kind, result.stderr)

    def test_replaced_blob_does_not_run_textconv(self):
        # See the nixpkgs test of the same name.
        sha = self.repo.commit({"net/foo/Makefile": makefile("foo-1.2.4")})
        marker = os.path.join(self.tmp, "pwned")
        evil = replaced_repo(
            os.path.join(self.tmp, "evil"), marker, self.repo.path,
            ["refs/remotes/" + b for b in BRANCHES.split()], sha, "net/foo/Makefile")
        result = self.lookup("-r", evil, fetched=None)
        self.assertFalse(os.path.exists(marker),
                         "the repository's textconv driver ran")

    def test_planted_repo_config_does_not_run(self):
        marker = os.path.join(self.tmp, "pwned")
        evil = planted_repo(
            os.path.join(self.tmp, "evil"), marker,
            refs=["refs/remotes/" + b for b in BRANCHES.split()])
        result = self.lookup("-r", evil, fetched=None)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(os.path.exists(marker),
                         "the repository's upload-pack ran")

    def test_identifier_per_branch(self):
        self.repo.publish("trunk", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4")}))
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.3", pkgrevision="2")}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/trunk", "net/foo", "foo-1.2.4", "-"),
            ("origin/pkgsrc-2026Q3", "net/foo", "foo-1.2.3nb2", "-"),
        ])

    def test_pkgrevision_zero_adds_no_suffix(self):
        self.assertEqual(self.identifier("foo-1.2.4", pkgrevision="0"),
                         "foo-1.2.4")

    def test_pkgname_first_substitution(self):
        # www/nginx-devel's form: only the first "-" is replaced.
        self.assertEqual(
            self.identifier("nginx-1.29.6-rc1",
                            pkgname="${DISTNAME:S/-/-devel-/1}",
                            pkgrevision="1"),
            "nginx-devel-1.29.6-rc1nb1")

    def test_pkgname_substitution_without_count(self):
        # www/apache24's form; the match is literal, not a regex.
        self.assertEqual(
            self.identifier("httpd-2.4.66",
                            pkgname="${DISTNAME:S/httpd/apache/}"),
            "apache-2.4.66")
        self.assertEqual(
            self.identifier("foo.x-1.0", pkgname="${DISTNAME:S/o.x/ox/}"),
            "foox-1.0")

    def test_pkgname_substitution_with_empty_replacement(self):
        # emulators/stella's form: the /1 must not eat the separator.
        for pkgname in ("${DISTNAME:S/-src//1}", "${DISTNAME:S/-src//}"):
            with self.subTest(pkgname=pkgname):
                self.assertEqual(
                    self.identifier("stella-6.7-src", pkgname=pkgname,
                                    pkgrevision="10"),
                    "stella-6.7nb10")

    def test_pkgname_substitution_without_separator_is_unknown(self):
        self.assertEqual(
            self.identifier("foo-1.0", pkgname="${DISTNAME:S/foo}"), "?")

    def test_pkgname_plain_distname(self):
        self.assertEqual(
            self.identifier("foo-1.2.4", pkgname="${DISTNAME}"),
            "foo-1.2.4")

    def test_unknown_pkgname_shapes_are_unknown(self):
        for pkgname in ("${PKGBASE}-${PKGVERSION}",
                        "${DISTNAME:S/-services//1:S/-v/-/1}",
                        "ex${DISTNAME}"):
            with self.subTest(pkgname=pkgname):
                self.assertEqual(
                    self.identifier("foo-1.2.4", pkgname=pkgname,
                                    pkgrevision="1"),
                    "?")

    def test_pkgname_not_built_on_distname(self):
        # devel/git-base's form: PKGNAME names the package by itself,
        # from its own variables, whatever DISTNAME says.
        for extra, pkgname, want in (
                ("V=\t2.5\n", "foo-bar-${V}", "foo-bar-2.5nb1"),
                ("", "gnome-3.38.1", "gnome-3.38.1nb1"),
                ("", "foo-bar-${NOPE}", "?"),
                ("V=\t2.5\n", "foo-bar-${V:S/./_/}", "?"),
                ("V=\t2.5\n", "foo-bar-$(V)", "?"),
                ("V=\t$(X)\n", "foo-bar-${V}", "?"),
                ("V=\t1\n", "foo-bar-$V", "?")):
            with self.subTest(pkgname=pkgname):
                self.assertEqual(
                    self.identifier("foo-1.2.4", pkgname=pkgname,
                                    pkgrevision="1", extra=extra),
                    want)

    def test_last_assignment_wins(self):
        self.assertEqual(
            self.identifier("foo-1.2.3", pkgrevision="1",
                            extra="DISTNAME=\tfoo-1.2.4\nPKGREVISION=\t3\n"),
            "foo-1.2.4nb3")

    def test_patch_ids_are_read_per_branch(self):
        # The backport exists on the quarterly branch only. Trunk has
        # just a file named after a longer id, which is no match.
        self.repo.publish("trunk", self.repo.commit({
            "net/foo/Makefile": makefile("foo-1.2.4"),
            "net/foo/patches/patch-CVE-2026-61030": "$NetBSD$\n",
        }))
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit({
            "net/foo/Makefile": makefile("foo-1.2.3", pkgrevision="1"),
            "net/foo/patches/patch-src_a.c":
                "$NetBSD$\n\nFix CVE-2026-91765 (GHSA-rgrp-mwpx-f6rm).\n",
            "net/foo/patches/patch-CVE-2026-6103":
                "$NetBSD$\n\nNo id in the body.\n",
            # Longer ids sharing a tracked prefix: no match, in a body
            # or in a file name.
            "net/foo/patches/patch-src_b.c":
                "$NetBSD$\n\nUnrelated CVE-2026-61030.\n",
            "net/foo/patches/patch-CVE-2026-61030": "$NetBSD$\n",
            # Another package's patch is not this package's.
            "net/bar/Makefile": makefile("bar-2.0"),
            "net/bar/patches/patch-x": "$NetBSD$\n\nCVE-2026-99999\n",
        }))
        self.repo.move_head_away()
        out = rows(self.lookup().stdout)
        self.assertEqual(out[0][3], "-")
        self.assertEqual(
            out[1][3], "CVE-2026-6103,CVE-2026-91765,GHSA-rgrp-mwpx-f6rm")

    def test_unreadable_patch_fails(self):
        # git grep failing (not "no match") must not print a row.
        files = {"net/foo/Makefile": makefile("foo-1.2.4"),
                 "net/foo/patches/patch-a": "$NetBSD$\n\nunique body\n"}
        self.publish_both(files)
        self.repo.drop_blob("origin/trunk", "net/foo/patches/patch-a")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git grep failed", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_several_packages(self):
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4"),
                           "net/bar/Makefile": makefile("bar-2.0")})
        out = rows(self.lookup(packages="net/foo net/bar").stdout)
        self.assertEqual([r[1:3] for r in out[:2]], [
            ("net/foo", "foo-1.2.4"), ("net/bar", "bar-2.0")])

    def test_uncut_quarterly_branch_is_absent(self):
        self.repo.publish("trunk", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4")}))
        self.repo.publish("pkgsrc-2026Q2", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.3")}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)[1],
                         ("origin/pkgsrc-2026Q3", "net/foo", "-", "absent"))

    def test_missing_older_quarterly_branch_fails(self):
        # Not "not cut yet" but a wrong name: a newer branch exists.
        self.repo.publish("trunk", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4")}))
        self.repo.publish("pkgsrc-2026Q4", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.3")}))
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pkgsrc-2026Q3", result.stderr)

    def test_newer_unlisted_quarterly_branch_is_read(self):
        # NetBSD cut a branch since the list was last edited.
        self.repo.publish("trunk", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4")}))
        old = self.repo.commit({"net/foo/Makefile": makefile("foo-1.2.3")})
        self.repo.publish("pkgsrc-2026Q2", old)
        self.repo.publish("pkgsrc-2026Q3", old)
        self.repo.publish("pkgsrc-2026Q4", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4", pkgrevision=1)}))
        self.repo.move_head_away()
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/trunk", "net/foo", "foo-1.2.4", "-"),
            ("origin/pkgsrc-2026Q3", "net/foo", "foo-1.2.3", "-"),
            ("origin/pkgsrc-2026Q4", "net/foo", "foo-1.2.4nb1", "-"),
        ])
        self.assertIn("warning: origin/pkgsrc-2026Q4", result.stderr)
        self.assertNotIn("pkgsrc-2026Q2", result.stderr)

    def test_every_newer_unlisted_quarterly_branch_is_read(self):
        # Two cuts went by: both are read, the newest first.
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q4", sha)
        self.repo.publish("pkgsrc-2027Q1", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/trunk", "origin/pkgsrc-2026Q3",
            "origin/pkgsrc-2027Q1", "origin/pkgsrc-2026Q4"])
        self.assertIn("warning: origin/pkgsrc-2027Q1", result.stderr)
        self.assertIn("warning: origin/pkgsrc-2026Q4", result.stderr)

    def test_listed_newest_quarterly_branch_draws_no_warning(self):
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q2", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(rows(result.stdout)), 2)
        self.assertEqual(result.stderr, "")

    def test_no_quarterly_listed_reads_no_quarterly(self):
        # A list without a quarterly branch asks for none.
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q4", sha)
        for branches in ("origin/trunk", sha):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)], [branches])
            self.assertEqual(result.stderr, "")

    def test_branch_listed_ahead_of_its_cut_is_still_absent(self):
        # Nothing newer than the newest listed name: nothing is added.
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        result = self.lookup(
            branches="origin/trunk origin/pkgsrc-2026Q4 origin/pkgsrc-2026Q3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/trunk", "origin/pkgsrc-2026Q4", "origin/pkgsrc-2026Q3"])
        self.assertEqual(rows(result.stdout)[1][2:], ("-", "absent"))
        self.assertEqual(result.stderr, "")

    def test_two_listed_quarterly_branches_add_nothing(self):
        # The list after a cut: the new branch and the one it
        # superseded, in either order.
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q4", sha)
        for branches in (
                "origin/trunk origin/pkgsrc-2026Q4 origin/pkgsrc-2026Q3",
                "origin/trunk origin/pkgsrc-2026Q3 origin/pkgsrc-2026Q4"):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)],
                             branches.split())
            self.assertEqual(result.stderr, "")
        # A third, newer than both, is the only one added.
        self.repo.publish("pkgsrc-2027Q1", sha)
        for branches in (
                "origin/trunk origin/pkgsrc-2026Q4 origin/pkgsrc-2026Q3",
                "origin/trunk origin/pkgsrc-2026Q3 origin/pkgsrc-2026Q4"):
            result = self.lookup(branches=branches)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([r[0] for r in rows(result.stdout)],
                             branches.split() + ["origin/pkgsrc-2027Q1"])
            self.assertEqual(result.stderr.count("warning:"), 1)

    def test_only_a_quarterly_name_is_a_new_quarterly_branch(self):
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q4-base", sha)
        self.repo.publish("pkgsrc-wip", sha)
        result = self.lookup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r[0] for r in rows(result.stdout)], [
            "origin/trunk", "origin/pkgsrc-2026Q3"])
        self.assertEqual(result.stderr, "")

    def test_local_branch_of_the_same_name_does_not_hide_it(self):
        # refs/heads/origin/pkgsrc-2026Q4 makes git print the remote
        # ref's short name as remotes/origin/pkgsrc-2026Q4. The new
        # branch must not drop out of the run in silence: the name is
        # ambiguous, and the run fails on it as it would for a listed
        # branch.
        sha = self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.repo.publish("pkgsrc-2026Q4", sha)
        self.repo.git("update-ref", "refs/heads/origin/pkgsrc-2026Q4", sha)
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("warning: origin/pkgsrc-2026Q4 is newer",
                      result.stderr)
        self.assertIn("ambiguous", result.stderr)

    def test_unlisted_branch_without_the_package_is_absent(self):
        # A package that left trunk before the cut is still on the
        # listed quarterly branch: the new branch must not fail the
        # run, which no edit to the list could then mend.
        sha = self.repo.commit({"net/bar/Makefile": makefile("bar-2.0")})
        self.repo.publish("trunk", sha)
        self.repo.publish("pkgsrc-2026Q4", sha)
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.3")}))
        self.repo.move_head_away()
        result = self.lookup(branches="origin/pkgsrc-2026Q3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("origin/pkgsrc-2026Q3", "net/foo", "foo-1.2.3", "-"),
            ("origin/pkgsrc-2026Q4", "net/foo", "-", "absent"),
        ])
        # Listed, the same branch is still an error.
        result = self.lookup(
            branches="origin/pkgsrc-2026Q4 origin/pkgsrc-2026Q3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("net/foo", result.stderr)

    def test_malformed_quarterly_name_fails(self):
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        result = self.lookup(branches="origin/trunk origin/pkgsrc-2026q3")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pkgsrc-2026q3", result.stderr)

    def test_missing_trunk_fails(self):
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit(
            {"net/foo/Makefile": makefile("foo-1.2.4")}))
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("origin/trunk", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_package_fails(self):
        self.publish_both({"net/bar/Makefile": makefile("bar-2.0")})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("net/foo", result.stderr)

    def test_missing_distname_fails(self):
        # Surfaced, not guessed; a readable but empty include is fine.
        self.publish_both({"net/foo/Makefile": "# $NetBSD$\n"
                           ".include \"../../net/foo/Makefile.common\"\n",
                           "net/foo/Makefile.common": "# $NetBSD$\n"})
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DISTNAME", result.stderr)
        self.assertEqual(result.stdout, "")

    def ok_rows(self, **kwargs):
        result = self.lookup(**kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return rows(result.stdout)

    def test_include_overrides_assignments_above_it(self):
        self.publish_both({
            "net/foo/Makefile":
                "PKGREVISION=\t4\nDISTNAME=\tfoo-0.9\n"
                ".include \"../../net/foo/Makefile.common\"\n",
            "net/foo/Makefile.common":
                "DISTNAME=\tfoo-1.0\nPKGREVISION=\t2\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0nb2", "foo-1.0nb2"])

    def test_makefile_common_is_read_per_branch(self):
        # The leftover PKGREVISION would expose a buffer carried over
        # from the previous row.
        inc = ".include \"../../net/foo/Makefile.common\"\n"
        self.repo.publish("trunk", self.repo.commit({
            "net/foo/Makefile": inc,
            "net/foo/Makefile.common":
                "DISTNAME=\tfoo-2.0\nPKGREVISION=\t3\n"}))
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit({
            "net/foo/Makefile": inc,
            "net/foo/Makefile.common": "DISTNAME=\tfoo-1.0\n"}))
        self.repo.move_head_away()
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-2.0nb3", "foo-1.0"])

    def test_only_one_level_of_includes(self):
        # A Makefile.common's own includes are not inlined but checked:
        # one that sets DISTNAME makes the identifier unknown.
        self.publish_both({
            "net/foo/Makefile":
                ".include \"../../net/foo/Makefile.common\"\n",
            "net/foo/Makefile.common":
                ".include \"../../net/bar/Makefile.common\"\n",
            "net/bar/Makefile.common": "DISTNAME=\tbar-1.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_include_spellings_are_inlined(self):
        # Tab or indented directives, and the same-directory form.
        for line in (".include\t\"../../net/foo/Makefile.common\"",
                     ".  include \"../../net/foo/Makefile.common\"",
                     ".include \"Makefile.common\"",
                     ".include \"options.mk\""):
            with self.subTest(line=line):
                self.publish_both({
                    "net/foo/Makefile": line + "\n",
                    "net/foo/Makefile.common":
                        "DISTNAME=\tfoo-1.0\nPKGNAME=\t${DISTNAME:S/-/-x-/}\n",
                    "net/foo/options.mk":
                        "DISTNAME=\tfoo-1.0\nPKGNAME=\t${DISTNAME:S/-/-x-/}\n",
                })
                self.assertEqual([r[2] for r in self.ok_rows()],
                                 ["foo-x-1.0", "foo-x-1.0"])

    def test_deeper_makefile_common_is_checked_not_inlined(self):
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\n"
                ".include \"../../net/foo/x/Makefile.common\"\n",
            "net/foo/x/Makefile.common": "PKGNAME=\tbar-1.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_makefile_version_beside_inlined_makefile_common(self):
        # devel/git-base's shape: PKGNAME in the Makefile, DISTNAME in
        # devel/git/Makefile.common, and the version in the
        # Makefile.version that Makefile.common includes beside it.
        for line in (".include \"../../devel/git/Makefile.version\"",
                     ".include \"Makefile.version\""):
            with self.subTest(line=line):
                self.publish_both({
                    "devel/git-base/Makefile":
                        "# $NetBSD$\n\n"
                        ".include \"../../devel/git/Makefile.common\"\n\n"
                        "PKGNAME=\tgit-base-${GIT_VERSION}\n"
                        ".include \"../../mk/bsd.pkg.mk\"\n",
                    "devel/git/Makefile.common":
                        "# $NetBSD$\n\n" + line + "\n\n"
                        "DISTNAME=\tgit-${GIT_VERSION}\n",
                    "devel/git/Makefile.version":
                        "# $NetBSD$\n\nGIT_VERSION=\t2.56.0\n",
                })
                self.assertEqual(
                    [r[2] for r in self.ok_rows(packages="devel/git-base")],
                    ["git-base-2.56.0", "git-base-2.56.0"])

    def test_own_makefile_version_is_inlined(self):
        self.publish_both({
            "net/foo/Makefile":
                ".include \"Makefile.version\"\n"
                "DISTNAME=\tfoo-${FOO_VERSION}\n",
            "net/foo/Makefile.version": "FOO_VERSION=\t1.2\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.2", "foo-1.2"])

    def test_makefile_version_of_another_package_is_checked_not_inlined(self):
        # Only a Makefile.version beside the file including it is
        # inlined; one from another directory sets a referenced
        # variable unseen, so the identifier is unknown.
        for files in (
                {"net/foo/Makefile":
                     ".include \"../../net/bar/Makefile.version\"\n"
                     "DISTNAME=\tfoo-${V}\n"},
                {"net/foo/Makefile":
                     ".include \"Makefile.common\"\n",
                 "net/foo/Makefile.common":
                     ".include \"../../net/bar/Makefile.version\"\n"
                     "DISTNAME=\tfoo-${V}\n"}):
            with self.subTest(files=sorted(files)):
                files["net/bar/Makefile.version"] = "V=\t1.0\n"
                self.publish_both(files)
                self.assertEqual([r[2] for r in self.ok_rows()],
                                 ["?", "?"])

    def test_makefile_version_includes_are_checked_not_inlined(self):
        # An inlined Makefile.version is a leaf: what it includes, even
        # from its own directory, is checked rather than read.
        self.publish_both({
            "net/foo/Makefile":
                ".include \"Makefile.common\"\n",
            "net/foo/Makefile.common":
                ".include \"Makefile.version\"\n"
                "DISTNAME=\tfoo-${V}\n",
            "net/foo/Makefile.version":
                ".include \"Makefile.common\"\nV=\t1.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])
        # Control: the same shape without the leaf's include is read,
        # so the "?" above comes from that include alone.
        self.publish_both({
            "net/foo/Makefile":
                ".include \"Makefile.common\"\n",
            "net/foo/Makefile.common":
                ".include \"Makefile.version\"\n"
                "DISTNAME=\tfoo-${V}\n",
            "net/foo/Makefile.version": "V=\t1.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0", "foo-1.0"])

    def test_missing_makefile_version_fails(self):
        # Inlined, so unreadable is an error, unless optional.
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\n.include \"Makefile.version\"\n",
        })
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("net/foo/Makefile.version", result.stderr)
        self.assertEqual(result.stdout, "")
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\n.sinclude \"Makefile.version\"\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0", "foo-1.0"])

    def test_framework_include_setting_pkgname_is_unknown(self):
        # lang/ruby/gem.mk's shape: the PKGNAME?= is one include down.
        self.publish_both({
            "devel/ruby-foo/Makefile":
                "DISTNAME=\tfoo-1.0\n"
                ".include \"../../lang/ruby/gem.mk\"\n"
                ".include \"../../mk/bsd.pkg.mk\"\n",
            "lang/ruby/gem.mk":
                ".include \"../../mk/bsd.fast.prefs.mk\"\n"
                ".include \"../../lang/ruby/modules.mk\"\n",
            "lang/ruby/modules.mk":
                "PKGNAME?=\t${RUBY_PKGPREFIX}-${DISTNAME}\n",
        })
        self.assertEqual(
            [r[2] for r in self.ok_rows(packages="devel/ruby-foo")],
            ["?", "?"])

    def test_framework_include_setting_a_referenced_variable(self):
        self.publish_both({
            "net/foo/Makefile":
                "V=\t1.0\nDISTNAME=\tfoo-${V}\n"
                ".include \"../../devel/bar/version.mk\"\n",
            "devel/bar/version.mk": "V=\t2.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_harmless_framework_includes_are_followed(self):
        # lang/python/tool.mk's shape: includes that set nothing the
        # identifier uses, one of them through a variable path whose
        # every candidate is clean.
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\nPKGREVISION=\t2\n"
                ".include \"../../lang/python/tool.mk\"\n"
                ".include \"../../mk/bsd.pkg.mk\"\n",
            "lang/python/tool.mk":
                "TOOL_DEPENDS+=\tpython\n"
                ".include \"../../lang/python/pyversion.mk\"\n",
            "lang/python/pyversion.mk":
                "PYPKGSRCDIR=\t../../lang/python313\n"
                ".include \"../../mk/bsd.fast.prefs.mk\"\n"
                ".include \"${PYPKGSRCDIR}/buildlink3.mk\"\n"
                ".include \"${PYPKGSRCDIR}/platname.mk\"\n",
            "lang/python313/platname.mk": "PY_PLATNAME=\tx\n",
            "lang/python312/platname.mk": "PY_PLATNAME=\ty\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0nb2", "foo-1.0nb2"])

    def test_variable_path_candidate_setting_pkgname_is_unknown(self):
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\n"
                ".include \"${PYPKGSRCDIR}/platname.mk\"\n",
            "lang/python313/platname.mk": "PY_PLATNAME=\tx\n",
            "lang/python312/platname.mk": "PKGREVISION=\t9\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_unresolvable_include_is_unknown(self):
        for line in (".include <bsd.prog.mk>",
                     ".include \"${DIR}\"",
                     ".include \"sub/dir.mk\""):
            with self.subTest(line=line):
                self.publish_both({"net/foo/Makefile":
                                   makefile("foo-1.0", extra=line + "\n")})
                self.assertEqual([r[2] for r in self.ok_rows()],
                                 ["?", "?"])

    def test_variable_path_outside_the_tree_is_unknown(self):
        # ${WRKSRC} is not in the tree, so a same-tail file there
        # proves nothing.
        self.publish_both({
            "net/foo/Makefile": makefile(
                "foo-1.0", extra=".include \"${WRKSRC}/platname.mk\"\n"),
            "lang/python313/platname.mk": "PY_PLATNAME=\tx\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_pkgname_without_distname(self):
        # meta-pkgs/gnome's shape.
        for extra, want in (("PKGNAME=\tgnome-3.38.1\nPKGREVISION=\t2\n",
                             "gnome-3.38.1nb2"),
                            ("V=\t1.2\nPKGNAME=\tlxqt-${V}\n", "lxqt-1.2"),
                            ("PKGNAME=\t${DISTNAME:S/a/b/}\n", "?")):
            with self.subTest(extra=extra):
                self.publish_both({"net/foo/Makefile": extra})
                self.assertEqual([r[2] for r in self.ok_rows()],
                                 [want, want])

    def test_optional_include_of_missing_inlined_file(self):
        for d in (".sinclude", ".-include", ".dinclude"):
            with self.subTest(d=d):
                self.publish_both({"net/foo/Makefile": makefile(
                    "foo-1.0", extra=d + " \"options.mk\"\n")})
                self.assertEqual([r[2] for r in self.ok_rows()],
                                 ["foo-1.0", "foo-1.0"])

    def test_glued_comment_and_immediate_reference(self):
        self.assertEqual(
            self.identifier("foo-${V}", extra="V=\t1.0#note\n"), "foo-1.0")
        self.assertEqual(
            self.identifier("foo-${V}", extra="W=\t1\nV:=\t${W}.0\n"), "?")

    def test_missing_makefile_version_from_makefile_common(self):
        # The level-1 path: required and missing is an error, optional
        # and missing reads nothing.
        common = "DISTNAME=\tfoo-1.0\n%s \"Makefile.version\"\n"
        self.publish_both({
            "net/foo/Makefile": ".include \"Makefile.common\"\n",
            "net/foo/Makefile.common": common % ".include",
        })
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("net/foo/Makefile.version", result.stderr)
        self.assertEqual(result.stdout, "")
        self.publish_both({
            "net/foo/Makefile": ".include \"Makefile.common\"\n",
            "net/foo/Makefile.common": common % ".sinclude",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0", "foo-1.0"])

    def test_makefile_version_is_read_per_branch(self):
        files = {
            "devel/git-base/Makefile":
                ".include \"../../devel/git/Makefile.common\"\n"
                "PKGNAME=\tgit-base-${GIT_VERSION}\n",
            "devel/git/Makefile.common":
                ".include \"Makefile.version\"\n"
                "DISTNAME=\tgit-${GIT_VERSION}\n",
        }
        self.repo.publish("trunk", self.repo.commit(dict(
            files, **{"devel/git/Makefile.version":
                      "GIT_VERSION=\t2.56.1\n"})))
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit(dict(
            files, **{"devel/git/Makefile.version":
                      "GIT_VERSION=\t2.55.0\n"})))
        self.repo.move_head_away()
        self.assertEqual(
            [r[2] for r in self.ok_rows(packages="devel/git-base")],
            ["git-base-2.56.1", "git-base-2.55.0"])

    def test_pkgname_variable_from_checked_include_is_unknown(self):
        # PKGNAME's own variable set in an include that is checked,
        # not read: the value cannot be known.
        self.publish_both({
            "net/foo/Makefile":
                "DISTNAME=\tfoo-1.0\nPKGNAME=\tbar-${V}\n"
                ".include \"../../devel/v/v.mk\"\n",
            "devel/v/v.mk": "V=\t2.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_compiler_mk_is_trusted_unread(self):
        # devel/git-base includes mk/compiler.mk, which includes
        # "compiler/${_compiler_}.mk" -- a path no candidate rule
        # resolves.  It never names a package, so it is trusted like
        # bsd.prefs.mk: unread, even when the branch lacks it or it
        # would look like it sets the identifier.
        for files in ({},
                      {"mk/compiler.mk":
                           ".include \"compiler/${_compiler_}.mk\"\n"
                           "PKGREVISION=\t9\n"}):
            with self.subTest(files=sorted(files)):
                for line in (".include \"../../mk/compiler.mk\"",
                             ".  include \"../../mk/compiler.mk\""):
                    files["net/foo/Makefile"] = makefile(
                        "foo-1.0", extra=line + "\n")
                    self.publish_both(files)
                    self.assertEqual([r[2] for r in self.ok_rows()],
                                     ["foo-1.0", "foo-1.0"])

    def test_missing_framework_include_is_unknown(self):
        self.publish_both({"net/foo/Makefile": makefile(
            "foo-1.0", extra=".include \"../../devel/nope/x.mk\"\n")})
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_non_include_lines_mentioning_include(self):
        self.assertEqual(
            self.identifier("foo-1.0", extra=".if !empty(X:Minclude)\n"
                            "Y=\t1\n.endif\n# .include \"x.mk\"\n"),
            "foo-1.0")

    def test_conditional_or_computed_assignments_are_unknown(self):
        for extra in (".if defined(X)\nPKGREVISION=\t3\n.endif\n",
                      ".  if 1\nV=\t2.0\n.  endif\n",
                      ".for x in a\nPKGNAME=\tbar-1.0\n.endfor\n",
                      "V!=\techo 2.0\n",
                      "V+=\tx\n"):
            with self.subTest(extra=extra):
                self.assertEqual(
                    self.identifier("foo-${V}", extra="V=\t1.0\n" + extra),
                    "?")

    def test_conditional_unrelated_assignment_is_fine(self):
        self.assertEqual(
            self.identifier("foo-1.0", extra=".if 1\nCONFIGURE_ARGS+=\tx\n"
                            ".else\nFOO=\t1\n.endif\n"),
            "foo-1.0")

    def test_conditional_in_options_mk_is_unknown(self):
        self.publish_both({
            "net/foo/Makefile": makefile(
                "foo-1.0", extra=".include \"options.mk\"\n"),
            "net/foo/options.mk":
                ".if !empty(PKG_OPTIONS:Mx)\nPKGNAME=\tfoo-x-1.0\n.endif\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_substitution_anchors_and_ampersand_are_unknown(self):
        for pkgname in ("${DISTNAME:S/^foo/lib&/}",
                        "${DISTNAME:S/foo/&-gui/}",
                        "${DISTNAME:S/^foo-/foo-docs-/1}",
                        "${DISTNAME:S/-1.0$//}"):
            with self.subTest(pkgname=pkgname):
                self.assertEqual(
                    self.identifier("foo-1.0", pkgname=pkgname), "?")

    def test_files_without_trailing_newline(self):
        self.publish_both({
            "net/foo/Makefile":
                ".include \"../../net/foo/Makefile.common\"\n"
                "PKGREVISION=\t5",
            "net/foo/Makefile.common": "V?=\t1.0\nDISTNAME=\tfoo-${V}",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0nb5", "foo-1.0nb5"])

    def test_distname_from_included_makefile_common(self):
        # emulators/qemu's shape: the version lives in Makefile.common
        # behind a ?= variable, PKGREVISION in the Makefile above the
        # include.
        self.publish_both({
            "emulators/qemu/Makefile":
                "# $NetBSD$\n\nPKGREVISION= 1\n"
                ".include \"../../emulators/qemu/Makefile.common\"\n"
                ".include \"options.mk\"\n"
                ".include \"../../devel/glib2/buildlink3.mk\"\n"
                ".include \"../../mk/bsd.pkg.mk\"\n",
            "emulators/qemu/options.mk":
                ".include \"../../mk/bsd.options.mk\"\n"
                ".if !empty(PKG_OPTIONS:Mgtk3)\n"
                ".  include \"../../x11/gtk3/buildlink3.mk\"\n"
                ".endif\n",
            "emulators/qemu/Makefile.common":
                "# $NetBSD$\n\nQEMU_VERSION?=\t11.1.1\n"
                "DISTNAME=\tqemu-${QEMU_VERSION}\n",
        })
        self.assertEqual(self.ok_rows(packages="emulators/qemu"), [
            ("origin/trunk", "emulators/qemu", "qemu-11.1.1nb1", "-"),
            ("origin/pkgsrc-2026Q3", "emulators/qemu", "qemu-11.1.1nb1",
             "-"),
        ])

    def test_makefile_common_of_another_package(self):
        self.publish_both({
            "net/foo/Makefile":
                ".include \"../../net/bar/Makefile.common\"\n",
            "net/bar/Makefile.common": "DISTNAME=\tbar-2.0\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["bar-2.0", "bar-2.0"])

    def test_include_is_read_in_place(self):
        # Assignments after the include override it; a ?= after a
        # plain assignment does not.
        self.publish_both({
            "net/foo/Makefile":
                "FOO_VERSION=\t1.5\n"
                ".include \"../../net/foo/Makefile.common\"\n"
                "PKGREVISION=\t4\n",
            "net/foo/Makefile.common":
                "FOO_VERSION?=\t1.0\nDISTNAME=\tfoo-${FOO_VERSION}\n"
                "PKGREVISION=\t2\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.5nb4", "foo-1.5nb4"])

    def test_conditional_assignment(self):
        # ?= sets an unset variable, never overrides a set one, and is
        # itself overridden by a later plain assignment.
        for extra, want in (("V?=\t1.0\nV?=\t9.9\n", "foo-1.0"),
                            ("V=\t1.1\nV?=\t9.9\n", "foo-1.1"),
                            ("V?=\t1.0\nV=\t2.0\n", "foo-2.0")):
            with self.subTest(extra=extra):
                self.assertEqual(self.identifier("foo-${V}", extra=extra),
                                 want)

    def test_conditional_assignment_after_include(self):
        self.publish_both({
            "net/foo/Makefile":
                ".include \"../../net/foo/Makefile.common\"\n"
                "V?=\t9\n",
            "net/foo/Makefile.common":
                "V=\t2.0\nDISTNAME=\tfoo-${V}\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-2.0", "foo-2.0"])

    def test_immediate_assignment(self):
        self.assertEqual(self.identifier("foo-${V}", extra="V:=\t1.2\n"),
                         "foo-1.2")

    def test_nested_variable_references(self):
        self.assertEqual(
            self.identifier("foo-${V}",
                            extra="MAJOR=\t3\nV=\t${MAJOR}.2\n"),
            "foo-3.2")

    def test_unset_variable_is_unknown(self):
        # A partly expanded value is still unknown.
        self.assertEqual(self.identifier("foo-${A}-${NOPE}",
                                         extra="A=\t1\n", pkgrevision="1"),
                         "?")

    def test_modifier_reference_is_unknown(self):
        self.assertEqual(self.identifier("foo-${V:S/1/2/}",
                                         extra="V=\t1.0\n"),
                         "?")

    def test_self_referencing_variables_are_unknown(self):
        # Must terminate, and must not guess.
        for extra in ("V=\t${V}\n", "V=\t${B}\nB=\t${V}\n"):
            with self.subTest(extra=extra):
                self.publish_both({"net/foo/Makefile":
                                   makefile("foo-${V}", extra=extra)})
                self.repo.fetched(days_ago=0)
                result = run([SCRIPT, "-b", BRANCHES, "-i", self.ids,
                              "-p", "net/foo", "-r", self.repo.path],
                             timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(rows(result.stdout)[0][2], "?")

    def test_unreadable_makefile_common_fails(self):
        self.publish_both({
            "net/foo/Makefile":
                ".include \"../../net/foo/Makefile.common\"\n"
                "DISTNAME=\tfoo-1.0\n",
        })
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("net/foo/Makefile.common", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_stale_clone_warns(self):
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        for fetched in (None, 2):
            with self.subTest(fetched=fetched):
                result = self.lookup(fetched=fetched)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("not fetched", result.stderr)

    def test_fresh_clone_does_not_warn(self):
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        self.assertEqual(self.lookup().stderr, "")

    def test_ids_file_without_ids_fails(self):
        self.publish_both({"net/foo/Makefile": makefile("foo-1.2.4")})
        with open(self.ids, "w") as f:
            f.write("# only a comment\n")
        result = self.lookup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No ids", result.stderr)

    def test_default_ids_file_is_next_to_the_script(self):
        result = run([SCRIPT, "-h"])
        self.assertIn(os.path.join(os.path.dirname(SCRIPT), "tracked-ids"),
                      result.stdout)

    def test_not_a_clone_fails(self):
        result = run([SCRIPT, "-b", BRANCHES, "-i", self.ids,
                      "-p", "net/foo", "-r", os.path.join(self.tmp, "nope")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Not a git clone", result.stderr)

    def test_help(self):
        result = run([SCRIPT, "-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)

    def test_extra_argument_is_a_usage_error(self):
        self.assertEqual(run([SCRIPT, "extra"]).returncode, 2)

    def test_assignment_after_closed_block_is_known(self):
        for block in (".if 1\nFOO=\t1\n.endif\n",
                      ".for x in a\nFOO=\t1\n.endfor\n"):
            with self.subTest(block=block):
                self.assertEqual(
                    self.identifier("foo-1.0",
                                    extra=block + "PKGREVISION=\t2\n"),
                    "foo-1.0nb2")

    def test_include_cycle_is_read_once(self):
        self.publish_both({
            "net/foo/Makefile": makefile(
                "foo-1.0", extra=".include \"../../devel/a/a.mk\"\n"),
            "devel/a/a.mk": ".include \"../../devel/b/b.mk\"\n",
            "devel/b/b.mk": ".include \"../../devel/a/a.mk\"\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0", "foo-1.0"])

    def chain(self, n):
        files = {"net/foo/Makefile": makefile(
            "foo-1.0", extra=".include \"../../devel/c0/c.mk\"\n")}
        for i in range(n):
            files["devel/c%d/c.mk" % i] = (
                ".include \"../../devel/c%d/c.mk\"\n" % (i + 1)
                if i + 1 < n else "X=\t1\n")
        self.publish_both(files)
        return [r[2] for r in self.ok_rows()]

    def test_include_chain_within_depth_limit(self):
        self.assertEqual(self.chain(9), ["foo-1.0", "foo-1.0"])

    def test_include_chain_beyond_depth_limit_is_unknown(self):
        self.assertEqual(self.chain(10), ["?", "?"])

    def test_variable_path_later_candidate_setting_pkgname(self):
        self.publish_both({
            "net/foo/Makefile": makefile(
                "foo-1.0", extra=".include \"${PYPKGSRCDIR}/platname.mk\"\n"),
            "lang/python312/platname.mk": "PY_PLATNAME=\tx\n",
            "lang/python313/platname.mk": "PKGREVISION=\t9\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_variable_path_matches_whole_tail_only(self):
        self.publish_both({
            "net/foo/Makefile": makefile(
                "foo-1.0", extra=".include \"${PYPKGSRCDIR}/platname.mk\"\n"),
            "lang/python313/platname.mk": "PY_PLATNAME=\tx\n",
            "lang/python313/platname.mk.orig": "PKGNAME=\tbar-1\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()],
                         ["foo-1.0", "foo-1.0"])

    def test_variable_path_is_resolved_per_branch(self):
        mk = makefile("foo-1.0", extra=".include \"${PYPKGSRCDIR}/platname.mk\"\n")
        self.repo.publish("trunk", self.repo.commit({
            "net/foo/Makefile": mk,
            "lang/python313/platname.mk": "PY_PLATNAME=\tx\n"}))
        self.repo.publish("pkgsrc-2026Q3", self.repo.commit({
            "lang/python312/platname.mk": "PKGREVISION=\t9\n"}))
        self.repo.move_head_away()
        self.assertEqual([r[2] for r in self.ok_rows()], ["foo-1.0", "?"])

    def test_include_setting_a_transitively_referenced_variable(self):
        self.publish_both({
            "net/foo/Makefile":
                "MAJOR=\t1\nV=\t${MAJOR}.0\nDISTNAME=\tfoo-${V}\n"
                ".include \"../../devel/bar/version.mk\"\n",
            "devel/bar/version.mk": "MAJOR=\t2\n",
        })
        self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_substitution_backslash_is_unknown(self):
        self.assertEqual(
            self.identifier("foo-1.0", pkgname="${DISTNAME:S/\\./_/}"), "?")

    def test_scanned_include_spellings_are_followed(self):
        for line in (".if 1\n.  include \"../../lang/ruby/modules.mk\"\n"
                     ".endif\n",
                     ".include\t\"../../lang/ruby/modules.mk\"\n",
                     ".sinclude \"../../lang/ruby/modules.mk\"\n",
                     ".-include \"../../lang/ruby/modules.mk\"\n"):
            with self.subTest(line=line):
                self.publish_both({
                    "net/foo/Makefile": makefile(
                        "foo-1.0", extra=".include \"../../lang/ruby/gem.mk\"\n"),
                    "lang/ruby/gem.mk": line,
                    "lang/ruby/modules.mk": "PKGNAME?=\tx-${DISTNAME}\n",
                })
                self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_top_level_sinclude_is_checked(self):
        for d in (".sinclude", ".-include", ".dinclude"):
            with self.subTest(d=d):
                self.publish_both({
                    "net/foo/Makefile": makefile(
                        "foo-1.0", extra=d + " \"../../devel/x/x.mk\"\n"),
                    "devel/x/x.mk": "PKGREVISION=\t7\n",
                })
                self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_other_includes_are_checked_not_inlined(self):
        for inc, path in (("version.mk", "net/foo/version.mk"),
                          ("../../net/bar/options.mk", "net/bar/options.mk"),
                          ("../../mk/other.mk", "mk/other.mk")):
            with self.subTest(inc=inc):
                self.publish_both({
                    "net/foo/Makefile": makefile(
                        "foo-1.0", extra=".include \"%s\"\n" % inc),
                    path: "PKGREVISION=\t7\n",
                })
                self.assertEqual([r[2] for r in self.ok_rows()], ["?", "?"])

    def test_every_trusted_include_is_skipped(self):
        # None of these exist in the fixture; trusted means not read.
        self.assertEqual(self.identifier("foo-1.0", extra="".join(
            ".include \"../../%s\"\n" % p for p in (
                "mk/bsd.prefs.mk", "mk/bsd.fast.prefs.mk",
                "mk/bsd.options.mk", "mk/bsd.pkg.mk",
                "devel/x/buildlink3.mk", "mk/x.buildlink3.mk"))),
            "foo-1.0")

    def test_expansion_pass_limit(self):
        def chain(n):
            extra = "".join("V%d=\t${V%d}\n" % (i, i + 1) for i in range(n - 1))
            return self.identifier("foo-${V0}", extra=extra + "V%d=\t1\n" % (n - 1))
        self.assertEqual(chain(10), "foo-1")
        self.assertEqual(chain(11), "?")
