"""Tests for what the helpers ship with: their defaults and tracked-ids.

Every other helper test passes its packages, branches, and ids as
options, so a typo in a baked-in default, or in scripts/tracked-ids,
passes them all and shows up only in a headless run.  A fixture
cannot catch one either: built from the defaults, it would repeat the
typo.  Only the real thing knows whether a port, a branch, or an id
exists, so these tests read it:

- the tracker's own page, for the ids in scripts/tracked-ids;
- the reference clones under ~/src, for the helpers that read a
  clone, each run the way the tracker's recipe runs it (RUNS below:
  with no arguments, unless the tracker says otherwise);
- the network, for debian-versions and nixpkgs-versions, and only
  when TRACKER_LIVE is set in the environment (`make check-live`).

A test skips where it has nothing to check: in the template, whose
scripts still hold their tokens; for a helper the tracker deleted;
and on a host without the clone.  A skip has checked nothing: read
the skips (-v) after seeding.  The clones are read as they are,
never fetched.

What passes is a default that names something real: a wrong but
existing package or branch is beyond these tests.  Run them
(`make check-live`) after any change to a helper's defaults, to
scripts/tracked-ids, or to RUNS below.
"""

import os
import re
import subprocess
import unittest

from helpers import GIT_ENV, HERE, rows, script

PAGE = os.path.join(HERE, os.pardir, "site", "content", "_index.md")
# The template keeps its tests away from any page; a tracker has one.
SEEDED = os.path.isfile(PAGE)
TOKEN = "{" "{"
STALE = re.compile(r"^\S+: .* not fetched in the last 24 hours; "
                   r"rows may be stale$")

# How the tracker's recipe (CLAUDE.md, the prompt) runs each helper:
# one argument list per run.  The bare run is the default.  Replace
# it where the recipe never makes it -- a package that sits at
# another path on an older channel, an import NetBSD keeps under
# dist/ -- with the runs the recipe does make, e.g.
#   "base-import-versions": [["-c", "dist/a/file.c", "netbsd"],
#                            ["freebsd"]],
# so that what is tested stays what the headless run types.
#
# Add every other run the recipe makes that names a package, port,
# branch, expression, or setting of its own (-b, -c, -d, -e, -p, -s): those names
# are in the recipe alone, so no default covers them, e.g.
#   "nixpkgs-versions": [[],
#                        ["-d", "pkgs/a/dir", "-e", "a.nix b.nix"]],
# A run that differs from a listed one only in the channels or
# branches it reads needs no entry.
RUNS = {
    "pkgsrc-versions": [[]],
    "freebsd-ports-versions": [[]],
    "openbsd-ports-versions": [[]],
    "base-import-versions": [["netbsd"], ["freebsd"], ["openbsd"]],
    "debian-versions": [[]],
    "nixpkgs-versions": [[]],
}

# What prints `absent` rows on purpose: a branch listed ahead of its
# cut, e.g. "origin/pkgsrc-2027Q1", until it exists; and a port that a
# branch has dropped or never had, as a (branch, port) pair, e.g.
# ("origin/main", "lang/php82").
ALLOW_ABSENT = set()

# The environment of a headless run, as far as the helpers go: the
# caller's own, without the GIT_* variables a helper must not obey.
LIVE_ENV = {k: v for k, v in os.environ.items()
            if not k.startswith("GIT_")}

LIVE = bool(os.environ.get("TRACKER_LIVE"))


def text(path):
    # newline="": a carriage return must reach the tests as it
    # reaches the helpers.
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def filled(name):
    """Skip the calling test in the template; fail on a leftover token.

    A token in a tracker (it has a page) is a seed left half done,
    which is a failure, not a reason to skip.
    """
    if TOKEN not in text(script(name)):
        return
    if SEEDED:
        raise AssertionError("scripts/%s still holds a %s token"
                             % (name, TOKEN))
    raise unittest.SkipTest("scripts/%s is not filled: not a seeded "
                            "tracker" % name)


def shipped(name):
    """Return the helper's path, or skip the calling test."""
    path = script(name)
    if not os.path.isfile(path):
        raise unittest.SkipTest("this tracker has no scripts/" + name)
    filled(name)
    return path


def has_clone(path):
    return os.path.exists(os.path.join(os.path.expanduser("~"), "src",
                                       path, ".git"))


def clone(path):
    """Skip the calling test unless ~/src has the clone."""
    if not has_clone(path):
        raise unittest.SkipTest("no clone at ~/src/" + path)


def runs(name):
    """Return the helper's RUNS entry, which must list a run."""
    if not RUNS[name]:
        raise AssertionError("RUNS lists no run of " + name)
    return RUNS[name]


def run(argv, env):
    return subprocess.run(argv, capture_output=True, text=True, env=env,
                          timeout=600)


class TrackedIds(unittest.TestCase):

    def setUp(self):
        filled("tracked-ids")
        # As the helpers read it: one pattern per line feed, less
        # the comments and the blank lines.
        self.ids = [line for line in
                    text(script("tracked-ids")).split("\n")
                    if line.strip(" \t") and not line.startswith("#")]

    def test_the_file_lists_an_id(self):
        self.assertTrue(self.ids)

    def test_an_id_is_one_word(self):
        # The helpers match whole lines as fixed strings: a trailing
        # blank, a carriage return, or a second word on the line is
        # part of the pattern, which then matches next to nothing.
        for found in self.ids:
            with self.subTest(id=found):
                self.assertRegex(found, r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    def test_no_id_is_listed_twice(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))

    def test_every_id_is_on_the_page(self):
        page = text(PAGE)
        for found in self.ids:
            with self.subTest(id=found):
                self.assertRegex(
                    page,
                    r"(?<![A-Za-z0-9_-])%s(?![A-Za-z0-9_-])"
                    % re.escape(found),
                    "%s is in scripts/tracked-ids but not on the page"
                    % found)


class CloneDefaults(unittest.TestCase):
    """Run each clone reader as the recipe does, on the real clone."""

    def lookup(self, name, args):
        result = run([shipped(name)] + args, GIT_ENV)
        self.assertEqual(result.returncode, 0, result.stderr)
        for line in result.stderr.splitlines():
            self.assertRegex(line, STALE)
        found = rows(result.stdout)
        self.assertTrue(found, "no rows")
        return found

    def assert_branches_exist(self, found):
        for row in found:
            if row[-1] == "absent" and not ALLOW_ABSENT & {row[0], row[:2]}:
                self.fail("%s on %s is not in the clone: a misspelt "
                          "default, or an entry for ALLOW_ABSENT"
                          % (row[1], row[0]))

    def test_pkgsrc_versions(self):
        shipped("pkgsrc-versions")
        clone("netbsd/pkgsrc")
        for args in runs("pkgsrc-versions"):
            with self.subTest(args=args):
                self.assert_branches_exist(
                    self.lookup("pkgsrc-versions", args))

    def test_freebsd_ports_versions(self):
        shipped("freebsd-ports-versions")
        clone("freebsd/ports")
        for args in runs("freebsd-ports-versions"):
            with self.subTest(args=args):
                self.assert_branches_exist(
                    self.lookup("freebsd-ports-versions", args))

    def test_openbsd_ports_versions(self):
        shipped("openbsd-ports-versions")
        clone("openbsd/ports")
        for args in runs("openbsd-ports-versions"):
            with self.subTest(args=args):
                self.assert_branches_exist(
                    self.lookup("openbsd-ports-versions", args))

    def test_base_import_versions(self):
        path = shipped("base-import-versions")
        ran = 0
        for args in runs("base-import-versions"):
            # The system is the last argument.  A tracker without
            # rows for a system sets that system's branch list to
            # `-` and never runs it.
            system = args[-1]
            if re.search(r"^%s_BRANCHES='-'$" % system.upper(),
                         text(path), re.MULTILINE):
                continue
            ran += 1
            with self.subTest(args=args):
                clone(system + "/src")
                found = self.lookup("base-import-versions", args)
                # `none` is a branch without the import.  On every
                # branch it is a dist tree that does not exist.
                self.assertTrue(
                    [row for row in found if row[1] != "none"],
                    "no branch has the import: check the dist tree")
        if not ran:
            self.skipTest("this tracker has no base rows")


@unittest.skipUnless(LIVE, "set TRACKER_LIVE=1 (make check-live) to "
                     "read the network")
class LiveDefaults(unittest.TestCase):
    """Run the two networked helpers as the recipe does."""

    def lookup(self, name, args, lagging=()):
        result = run([shipped(name)] + args, LIVE_ENV)
        self.assertIn(result.returncode, (0,) + tuple(lagging),
                      result.stderr)
        found = rows(result.stdout)
        self.assertTrue(found, "no rows")
        return found

    def test_debian_versions(self):
        # A source no suite has is a misspelt name; one that some
        # suites lack is ordinary.
        shipped("debian-versions")
        for args in runs("debian-versions"):
            with self.subTest(args=args):
                found = self.lookup("debian-versions", args)
                for source in sorted({row[1] for row in found}):
                    self.assertTrue(
                        [row for row in found
                         if row[1] == source and row[-1] != "absent"],
                        "no suite has the source " + source)

    def test_nixpkgs_versions(self):
        # One version column per expression, between the channel and
        # the ids.  An expression no channel has a version for is a
        # misspelt file or attribute.
        shipped("nixpkgs-versions")
        clone("nixos/nixpkgs")
        for args in runs("nixpkgs-versions"):
            with self.subTest(args=args):
                # Exit status 3 is a channel ahead of the clone: the
                # clone wants a fetch, the defaults are not at fault,
                # and the other channels still print.
                found = self.lookup("nixpkgs-versions", args,
                                    lagging=(3,))
                for column in range(1, len(found[0]) - 1):
                    self.assertTrue(
                        [row for row in found
                         if len(row) > column and row[column]
                         not in ("-", "?", "none", "absent",
                                 "unresolved")],
                        "no channel has a version in column %d" % column)


if __name__ == "__main__":
    unittest.main()
