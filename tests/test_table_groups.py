"""Tests for scripts/table-groups: the order of this tracker's groups.

scripts/check-shape holds the page to whatever order the file lists.
This tracker's rule is alphabetical -- Mercurial, the primary upstream,
first; then the other upstream groups, then the distributions, each
kind regardless of case -- so the file itself is held to that rule
here.
"""

import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GROUPS = os.path.join(HERE, os.pardir, "scripts", "table-groups")
PRIMARY = "Mercurial"


def groups():
    """Return the file's (kind, name) pairs, in file order."""
    pairs = []
    with open(GROUPS, encoding="utf-8") as handle:
        for line in handle:
            words = line.split()
            if not words or words[0].startswith("#"):
                continue
            pairs.append((words[0], " ".join(words[1:])))
    return pairs


def names(kind):
    return [name for (found, name) in groups() if found == kind]


class TableGroupsOrder(unittest.TestCase):

    def test_the_file_lists_both_kinds(self):
        self.assertTrue(names("upstream"))
        self.assertTrue(names("distribution"))
        self.assertEqual({kind for (kind, _) in groups()},
                         {"upstream", "distribution"})

    def test_the_primary_upstream_comes_first(self):
        self.assertEqual(names("upstream")[0], PRIMARY)

    def test_the_other_upstream_groups_are_alphabetical(self):
        rest = names("upstream")[1:]
        self.assertEqual(rest, sorted(rest, key=str.casefold))

    def test_the_distributions_are_alphabetical(self):
        found = names("distribution")
        self.assertEqual(found, sorted(found, key=str.casefold))

    def test_no_group_is_listed_twice(self):
        found = [name.casefold() for (_, name) in groups()]
        self.assertEqual(len(found), len(set(found)))


if __name__ == "__main__":
    unittest.main()
