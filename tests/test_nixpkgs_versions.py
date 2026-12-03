"""Tests for scripts/nixpkgs-versions, the per-channel package lookup.

Each tracked expression under the package directory pins a version;
the script prints one version column per expression, and the tracked
ids named anywhere in the package directory (file names or contents).
Channel pointers come from a loopback HTTP stand-in for
channels.nixos.org.
"""

import os

from helpers import (BAD_URLS, MISSING, FixtureRepo, FixtureServer,
                     FixtureWeb, TempDirTest, planted_repo, replaced_repo,
                     rows, run, script)

SCRIPT = script("nixpkgs-versions")
PKG_DIR = "pkgs/servers/http/foo"
IDS = "# comment\nCVE-2026-6103\nCVE-2026-91765\n"


def expr(version, extra=""):
    return ('{ lib, stdenv }:\nstdenv.mkDerivation {\n  pname = "foo";\n'
            '  version = "%s";\n%s}\n' % (version, extra))


def tree(stable, mainline=None, extra=None):
    files = {PKG_DIR + "/stable.nix": expr(stable)}
    if mainline is not None:
        files[PKG_DIR + "/mainline.nix"] = expr(mainline)
    files.update(extra or {})
    return files


class NixpkgsVersionsTest(TempDirTest):
    def setUp(self):
        super().setUp()
        self.repo = FixtureRepo(os.path.join(self.tmp, "nixpkgs"))
        self.web = FixtureWeb(os.path.join(self.tmp, "channels"))
        self.server = FixtureServer(self.web)
        self.addCleanup(self.server.close)
        self.ids = os.path.join(self.tmp, "ids")
        with open(self.ids, "w") as f:
            f.write(IDS)

    def channel(self, name, sha):
        self.web.put(name + "/git-revision", sha)

    def lookup(self, *args, exprs="stable.nix mainline.nix", fetched=0,
               pending=""):
        """Run the script; pending=None leaves -p out, so the
        script's built-in pending list applies."""
        if fetched is not None:
            self.repo.fetched(days_ago=fetched)
        opts = [] if pending is None else ["-p", pending]
        return run([SCRIPT, "-c", self.server.url(), "-d", PKG_DIR,
                    "-e", exprs, "-i", self.ids] + opts
                   + ["-r", self.repo.path] + list(args))

    def test_non_loopback_channel_url_is_refused(self):
        for url in BAD_URLS:
            with self.subTest(url=url):
                result = self.lookup("-c", url, "nixos-unstable")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Invalid base URL", result.stderr)

    def test_unsafe_names_are_refused(self):
        for kind, args, exprs in (
                ("channel", ["--", "-x"], "stable.nix"),
                ("channel", ["--", "x;y"], "stable.nix"),
                ("channel", ["--", "../x"], "stable.nix"),
                ("channel", ["--", "/x"], "stable.nix"),
                ("directory", ["-d", "../x"], "stable.nix"),
                ("directory", ["-d", "/pkgs/x"], "stable.nix"),
                ("directory", ["-d", "--output=x"], "stable.nix"),
                ("directory", ["-d", "pkgs/a;b"], "stable.nix"),
                # With a channel named: the built-in list is a
                # placeholder in the template, and is checked first.
                ("pending name", ["-p", "x;y", "nixos-unstable"],
                 "stable.nix"),
                ("pending name", ["-p", "nixos-27.05 ../x",
                                  "nixos-unstable"], "stable.nix"),
                ("expression", [], "-x"),
                ("expression", [], "/x.nix"),
                ("expression", [], "a$b.nix"),
                ("expression", [], "a..b")):
            with self.subTest(args=args, exprs=exprs):
                result = self.lookup(*args, exprs=exprs)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Invalid " + kind, result.stderr)

    def test_replaced_blob_does_not_run_textconv(self):
        # A repository built from plain files: the clone's objects via
        # alternates, and a replace ref that turns the file the helper
        # reads into a commit, whose diff runs a textconv driver.
        sha = self.repo.commit(tree("1.30.3", "1.31.2"))
        self.repo.publish("master", sha)
        marker = os.path.join(self.tmp, "pwned")
        evil = replaced_repo(os.path.join(self.tmp, "evil"), marker,
                             self.repo.path,
                             ["refs/remotes/origin/master"], sha,
                             PKG_DIR + "/stable.nix")
        result = self.lookup("-r", evil, "branch:master")
        self.assertFalse(os.path.exists(marker),
                         "the repository's textconv driver ran")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_planted_repo_config_does_not_run(self):
        self.channel("nixos-unstable", MISSING)
        for n, channel in enumerate(("branch:master", "nixos-unstable")):
            with self.subTest(channel=channel):
                # A repository and marker per path, so one regression
                # does not fail the other subtest as well.
                marker = os.path.join(self.tmp, "pwned-%d" % n)
                evil = planted_repo(os.path.join(self.tmp, "evil-%d" % n),
                                    marker,
                                    refs=["refs/remotes/origin/master"])
                result = self.lookup("-r", evil, channel)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(os.path.exists(marker),
                                 "the repository's upload-pack ran")

    def test_channel_and_branch_rows(self):
        old = self.repo.commit(tree("1.30.3", "1.31.2"))
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable", old)
        self.repo.move_head_away()
        result = self.lookup("branch:master", "nixos-unstable")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("branch:master", "1.30.4", "1.31.3", "-"),
            ("nixos-unstable", "1.30.3", "1.31.2", "-"),
        ])

    def test_single_expression(self):
        self.repo.publish("master", self.repo.commit(tree("1.26.1")))
        out = rows(self.lookup("branch:master", exprs="stable.nix").stdout)
        self.assertEqual(out, [("branch:master", "1.26.1", "-")])

    def test_patch_ids_are_read_per_revision(self):
        # The backport is at the channel's revision only, in a
        # subdirectory, named by file and in a body.
        plain = self.repo.commit(tree("1.30.3", "1.31.2", {
            # Outside the package directory: not this package's.
            "pkgs/other/CVE-2026-6103.patch": "CVE-2026-91765\n",
        }))
        patched = self.repo.commit(tree("1.30.3", "1.31.2", {
            PKG_DIR + "/patches/CVE-2026-6103.patch": "--- a\n+++ b\n",
            PKG_DIR + "/fix.patch": "Fixes CVE-2026-91765.\n",
            # A longer id sharing a tracked prefix: not a match.
            PKG_DIR + "/other.patch": "Unrelated CVE-2026-61030.\n",
            PKG_DIR + "/CVE-2026-61030.patch": "--- a\n+++ b\n",
        }))
        self.repo.publish("master", plain)
        self.channel("nixos-26.05", patched)
        self.repo.move_head_away()
        out = rows(self.lookup("branch:master", "nixos-26.05").stdout)
        self.assertEqual(out[0][3], "-")
        self.assertEqual(out[1][3], "CVE-2026-6103,CVE-2026-91765")

    def test_unreadable_file_fails(self):
        files = tree("1.30.3", "1.31.2", {PKG_DIR + "/fix.patch":
                                          "unique body\n"})
        sha = self.repo.commit(files)
        self.repo.publish("master", sha)
        self.repo.drop_blob(sha, PKG_DIR + "/fix.patch")
        result = self.lookup("branch:master")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git grep failed", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_templated_version_fails(self):
        files = tree("1.30.4", "1.31.3")
        files[PKG_DIR + "/mainline.nix"] = expr("${major}.${minor}")
        self.repo.publish("master", self.repo.commit(files))
        result = self.lookup("branch:master")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mainline.nix", result.stderr)

    def test_missing_expression_fails(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4")))
        result = self.lookup("branch:master")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mainline.nix", result.stderr)

    def test_unparseable_version_fails(self):
        files = tree("1.30.4", "1.31.3")
        files[PKG_DIR + "/mainline.nix"] = expr("x").replace(
            'version = "x";', "version = base.version;")
        self.repo.publish("master", self.repo.commit(files))
        result = self.lookup("branch:master")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mainline.nix", result.stderr)

    def test_unknown_revision_is_unresolved(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.channel("nixos-unstable", "0" * 40)
        result = self.lookup("nixos-unstable")
        self.assertEqual(result.returncode, 3)
        self.assertIn(" of nixos-unstable ", result.stderr)
        self.assertIn("fetch the clone", result.stderr)
        self.assertEqual(rows(result.stdout),
                         [("nixos-unstable", "-", "-", "unresolved")])

    def test_unresolved_row_has_a_column_per_expression(self):
        self.repo.publish("master", self.repo.commit(tree("1.26.1")))
        self.channel("nixos-unstable", "0" * 40)
        result = self.lookup("nixos-unstable", exprs="stable.nix")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(rows(result.stdout),
                         [("nixos-unstable", "-", "unresolved")])

    def test_unknown_revision_does_not_stop_later_channels(self):
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable-small", "0" * 40)
        self.channel("nixos-unstable", new)
        result = self.lookup("nixos-unstable", "nixos-unstable-small",
                             "branch:master")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(rows(result.stdout), [
            ("nixos-unstable", "1.30.4", "1.31.3", "-"),
            ("nixos-unstable-small", "-", "-", "unresolved"),
            ("branch:master", "1.30.4", "1.31.3", "-"),
        ])
        warnings = [l for l in result.stderr.splitlines()
                    if "fetch the clone" in l]
        self.assertEqual(len(warnings), 1, result.stderr)
        self.assertIn(" of nixos-unstable-small ", warnings[0])

    def test_resolved_channels_exit_zero(self):
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable", new)
        result = self.lookup("nixos-unstable", "branch:master")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("unresolved", result.stdout)

    def test_pointer_that_is_not_a_commit_id_fails(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4", "1.31.3")))
        # HEAD resolves in the clone; an error page or an empty body
        # must not pass for an unresolved revision either.
        for body in ("HEAD", "<html>Not Found</html>", "", "0" * 39,
                     "A" * 40):
            with self.subTest(body=body):
                self.channel("nixos-unstable", body)
                result = self.lookup("nixos-unstable")
                self.assertEqual(result.returncode, 1)
                self.assertIn("not a commit id", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_unreadable_channel_pointer_fails(self):
        result = self.lookup("nixos-99.99")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("nixos-99.99", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_fatal_channel_stops_the_run(self):
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable", new)
        result = self.lookup("nixos-unstable", "nixos-99.99",
                             "branch:master")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(rows(result.stdout),
                         [("nixos-unstable", "1.30.4", "1.31.3", "-")])

    def test_missing_branch_fails(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        result = self.lookup("branch:release-99.99")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("release-99.99", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_pending_channel_without_a_pointer_is_absent(self):
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable", new)
        result = self.lookup("nixos-27.05", "nixos-unstable",
                             pending="nixos-27.05-small nixos-27.05")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(rows(result.stdout), [
            ("nixos-27.05", "-", "-", "absent"),
            ("nixos-unstable", "1.30.4", "1.31.3", "-"),
        ])

    def test_pending_branch_the_clone_lacks_is_absent(self):
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        result = self.lookup("branch:release-27.05", "branch:master",
                             pending="branch:release-27.05")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(rows(result.stdout), [
            ("branch:release-27.05", "-", "-", "absent"),
            ("branch:master", "1.30.4", "1.31.3", "-"),
        ])

    def test_absent_row_has_a_column_per_expression(self):
        self.repo.publish("master", self.repo.commit(tree("1.26.1")))
        result = self.lookup("nixos-27.05", "branch:release-27.05",
                             exprs="stable.nix",
                             pending="nixos-27.05 branch:release-27.05")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("nixos-27.05", "-", "absent"),
            ("branch:release-27.05", "-", "absent"),
        ])

    def test_pending_names_that_exist_are_read(self):
        # Being listed as pending must not hide a channel or branch
        # once it is there.
        old = self.repo.commit(tree("1.30.3", "1.31.2"))
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("release-27.05", new)
        self.repo.publish("nixos-27.05", old)
        self.channel("nixos-27.05", old)
        self.repo.move_head_away()
        result = self.lookup("nixos-27.05", "branch:release-27.05",
                             pending="nixos-27.05 branch:release-27.05")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), [
            ("nixos-27.05", "1.30.3", "1.31.2", "-"),
            ("branch:release-27.05", "1.30.4", "1.31.3", "-"),
        ])

    def test_only_a_pending_name_may_be_absent(self):
        # The same 404 and the same missing ref, for names the pending
        # list does not hold: a prefix or a sibling must not match.
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        for name in ("nixos-27.05", "nixos-27.05-small",
                     "branch:release-27.05"):
            with self.subTest(name=name):
                result = self.lookup(
                    name, pending="nixos-27.0 nixos-27.05-smal "
                    "release-27.05 branch:release-27.0 "
                    "branch:nixos-27.05 branch:nixos-27.05-small "
                    "nixos-27x05 nixos-27x05-small "
                    "branch:release-27x05")
                self.assertEqual(result.returncode, 1)
                self.assertIn(name.split(":")[-1], result.stderr)
                self.assertEqual(result.stdout, "")

    def test_pending_channel_with_a_failing_pointer_fails(self):
        # Only "not there" is an answer: a server error is a failure.
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        for code in (400, 401, 403, 410, 500, 503):
            with self.subTest(code=code):
                self.server.fail_with("/nixos-27.05/git-revision", code)
                result = self.lookup("nixos-27.05", pending="nixos-27.05")
                self.assertEqual(result.returncode, 1)
                self.assertIn("Cannot read the channel pointer for "
                              "nixos-27.05 (HTTP %d)" % code,
                              result.stderr)
                self.assertEqual(result.stdout, "")

    def test_pending_channel_with_an_unreachable_server_fails(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        result = self.lookup("-c", "http://127.0.0.1:1", "nixos-27.05",
                             pending="nixos-27.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot read the channel pointer for nixos-27.05",
                      result.stderr)
        self.assertEqual(result.stdout, "")

    def test_pending_channel_ahead_of_the_clone_is_unresolved(self):
        # The channel has just published and the clone has not been
        # fetched since: unresolved, as for any channel, never absent.
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.channel("nixos-27.05", "0" * 40)
        result = self.lookup("nixos-27.05", pending="nixos-27.05")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(rows(result.stdout),
                         [("nixos-27.05", "-", "-", "unresolved")])

    def test_built_in_pending_list(self):
        # Without -p the script's own list applies; -p replaces it
        # rather than adding to it. A template with no pending names
        # has nothing to check.
        usage = run([SCRIPT, "-h"]).stdout
        line = [l for l in usage.splitlines() if l.startswith("-p\t")][0]
        default = line[line.index("(default: ") + 10:-1].split()
        if default == ["none"]:
            self.skipTest("no built-in pending names")
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        for name in default:
            with self.subTest(name=name):
                result = self.lookup(name, pending=None)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(rows(result.stdout),
                                 [(name, "-", "-", "absent")])
                for other in ("", "nixos-27.05"):
                    result = self.lookup(name, pending=other)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")

    def test_pending_channel_the_clone_knows_is_not_absent(self):
        # The channel's branch is in the clone, so the channel has
        # published: a 404 for its pointer is a failure, not "not yet".
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("nixos-27.05", new)
        result = self.lookup("nixos-27.05", pending="nixos-27.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot read the channel pointer for nixos-27.05 "
                      "(HTTP 404)", result.stderr)
        self.assertEqual(result.stdout, "")

    def dangling(self, ref):
        """Point origin/<ref> at a commit the clone does not have."""
        path = os.path.join(self.repo.path, ".git", "refs", "remotes",
                            "origin", ref)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(MISSING + "\n")

    def test_pending_branch_with_a_broken_ref_fails(self):
        # The ref is there but does not resolve: a damaged clone, not
        # a branch that has not been cut.
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.dangling("release-27.05")
        result = self.lookup("branch:release-27.05",
                             pending="branch:release-27.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot look up origin/release-27.05",
                      result.stderr)
        self.assertEqual(result.stdout, "")

    def test_pending_name_with_a_ref_to_a_non_commit_fails(self):
        sha = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", sha)
        blob = self.repo.git("rev-parse",
                             sha + ":" + PKG_DIR + "/stable.nix")
        for name, ref in (("branch:release-27.05", "release-27.05"),
                          ("nixos-27.05", "nixos-27.05")):
            with self.subTest(name=name):
                self.repo.publish(ref, blob)
                result = self.lookup(name, pending=name)
                self.assertEqual(result.returncode, 1)
                self.assertIn("27.05", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_pending_channel_with_a_broken_ref_fails(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.dangling("nixos-27.05")
        result = self.lookup("nixos-27.05", pending="nixos-27.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot look up origin/nixos-27.05", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_pointer_is_not_carried_over_between_channels(self):
        # An empty answer after a good one must not reuse the good
        # channel's revision.
        new = self.repo.commit(tree("1.30.4", "1.31.3"))
        self.repo.publish("master", new)
        self.channel("nixos-unstable", new)
        self.channel("nixos-unstable-small", "")
        result = self.lookup("nixos-unstable", "nixos-unstable-small")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a commit id", result.stderr)
        self.assertEqual(rows(result.stdout),
                         [("nixos-unstable", "1.30.4", "1.31.3", "-")])

    def test_absent_does_not_hide_unresolved(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.channel("nixos-unstable", "0" * 40)
        result = self.lookup("nixos-unstable", "nixos-27.05",
                             "branch:release-27.05",
                             pending="nixos-27.05 branch:release-27.05")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(rows(result.stdout), [
            ("nixos-unstable", "-", "-", "unresolved"),
            ("nixos-27.05", "-", "-", "absent"),
            ("branch:release-27.05", "-", "-", "absent"),
        ])

    def test_stale_clone_warns(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        for fetched in (None, 2):
            with self.subTest(fetched=fetched):
                result = self.lookup("branch:master", fetched=fetched)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("not fetched", result.stderr)

    def test_fresh_clone_does_not_warn(self):
        self.repo.publish("master", self.repo.commit(tree("1.30.4",
                                                          "1.31.3")))
        self.assertEqual(self.lookup("branch:master").stderr, "")

    def test_help(self):
        result = run([SCRIPT, "-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)
