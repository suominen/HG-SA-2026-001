"""Tests for scripts/check-shape, the tracker prose and log size check.

Each fixture is a minimal tracker page.  Every test drives the real
script as a subprocess: a copy of it beside the fixture's own
table-groups file, so that the fixtures do not depend on the groups
this tracker lists.  The last test runs the script in place against
this tracker's own page, so `make check` fails once any section
outgrows its budget, a mirroring row disagrees with its base row, or
anything is out of order.
"""

import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, os.pardir)
SCRIPT = os.path.join(ROOT, "scripts", "check-shape")
PAGE = os.path.join(ROOT, "site", "content", "_index.md")

# The description each kind of offence carries, anchored so that
# "bullet" cannot match "sub-bullet".
PARAGRAPH = ": paragraph is "
BULLET = ": bullet is "
LEAD = ": log lead is "
SUB_BULLET = ": log sub-bullet is "
ENTRY = ": log entry is "


def lines(n, word="word"):
    """n lines of filler prose, joined with newlines."""
    return "\n".join("%s %d" % (word, i) for i in range(n))


def indented(text, prefix):
    """Indent every line after the first by prefix."""
    first, *rest = text.split("\n")
    return "\n".join([first] + [prefix + line for line in rest])


# The groups the fixtures are checked against, deliberately not this
# tracker's.  PHP is listed out of alphabetical order, so that a test
# passing by alphabet alone would be caught.
UPSTREAM = ("zstd", "Chromium", "Erlang/OTP", "Firefox", "MariaDB",
            "Mercurial", "MySQL", "Node.js", "Python", "PHP")
DISTRIBUTIONS = ("Debian", "FreeBSD", "FreeBSD ports", "NetBSD", "NixOS",
                 "nixpkgs", "OpenBSD ports", "pkgsrc", "Rocky Linux")


def groups_file(upstream=UPSTREAM, distributions=DISTRIBUTIONS):
    """The text of a table-groups file."""
    return "# A comment.\n\n" + "".join(
        ["upstream %s\n" % name for name in upstream]
        + ["\n"]
        + ["distribution %s\n" % name for name in distributions])


DEFAULT_TABLE = "| a | b |\n|---|---|\n{.distros}"


def page(distro="", log="", summary="", intro="Intro paragraph.",
         log_intro="Intro paragraph.", references="",
         heading="## Patch status", table=DEFAULT_TABLE):
    """A tracker page with the given section bodies."""
    return textwrap.dedent("""\
        ---
        title: "x"
        ---

        ## Summary

        {summary}

        {heading}

        {intro}

        {table}

        {distro}

        ## Verification log

        {log_intro}

        {{{{< details summary="Full verification log" >}}}}
        #### Upstream

        {log}
        {{{{< /details >}}}}

        ## References

        {references}
        """).format(summary=summary, heading=heading, intro=intro,
                    table=table, distro=distro, log_intro=log_intro,
                    log=log, references=references)


HEADER = ("| Distribution | Package | Current version | First fixed "
          "| Fixed since | Status |\n|---|---|---|---|---|---|")

FIXED = ":white_check_mark: Fixed"
STAGED = ":warning: Staged"
VULNERABLE = ":x: Vulnerable"


def row(distro, release, pkg, version, first, since, status):
    """A table row; the Distribution cell carries the release too."""
    return "| %s %s | `%s` | `%s` | %s | %s | %s |" % (
        distro, release, pkg, version, first, since, status)


def table(*rows, marker="{.distros}"):
    """A patch-status table of the given rows, tagged as a distros
    table unless marker says otherwise."""
    return "\n".join((HEADER,) + rows + ((marker,) if marker else ()))


def line_of(text, needle):
    """1-based number of the first line equal to needle."""
    return text.split("\n").index(needle) + 1


def line_with(text, needle):
    """1-based number of the first line containing needle."""
    return next(i + 1 for i, line in enumerate(text.split("\n"))
                if needle in line)


def via_line(text):
    """1-based number of the fixture's via row (the python3-zstd one)."""
    return next(i + 1 for i, line in enumerate(text.split("\n"))
                if "python3-zstd" in line)


class CheckShapeTest(unittest.TestCase):

    def run_script(self, args, cwd=None, data=None):
        return subprocess.run([SCRIPT] + args, capture_output=True,
                              text=data is None, cwd=cwd, timeout=30)

    def run_on(self, text, raw=None, groups=None):
        """Run a copy of the script on the page, beside a table-groups
        file holding groups (None for the fixture groups, False for
        no file at all)."""
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "check-shape")
            shutil.copy(SCRIPT, script)
            if groups is not False:
                if groups is None:
                    groups = groups_file()
                if isinstance(groups, str):
                    groups = groups.encode()
                with open(os.path.join(tmp, "table-groups"), "wb") as f:
                    f.write(groups)
            path = os.path.join(tmp, "_index.md")
            with open(path, "wb") as f:
                f.write(raw if raw is not None else text.encode())
            return subprocess.run([script, path], capture_output=True,
                                  text=True, timeout=30)

    def assertClean(self, text, groups=None):
        result = self.run_on(text, groups=groups)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.returncode, 0, result.stderr)

    def assertFlags(self, text, *kinds, groups=None):
        """Assert exactly one offence per given kind, in order."""
        result = self.run_on(text, groups=groups)
        self.assertEqual(result.returncode, 1, result.stderr)
        found = result.stdout.splitlines()
        self.assertEqual(len(found), len(kinds), result.stdout)
        for line, kind in zip(found, kinds):
            self.assertIn(kind, line)
        return found

    # Per-distro prose

    def test_clean_page_passes(self):
        distro = "### Debian\n\n" + lines(8) + "\n\n- " + indented(
            lines(8), "  ")
        log = "- **Debian** (via x):\n  - " + indented(lines(6), "    ")
        self.assertClean(page(distro=distro, log=log))

    def test_long_distro_paragraph_is_flagged(self):
        found = self.assertFlags(page(distro="### Debian\n\n" + lines(9)),
                                 PARAGRAPH)
        self.assertIn("9 lines (limit 8)", found[0])

    def test_offence_names_file_and_line(self):
        text = page(distro="### Debian\n\n" + lines(9, "longpara"))
        found = self.assertFlags(text, PARAGRAPH)
        self.assertIn("_index.md:%d:" % line_of(text, "longpara 0"),
                      found[0])

    def test_long_distro_bullet_is_flagged(self):
        distro = "### Debian\n\n- " + indented(lines(9), "  ")
        self.assertFlags(page(distro=distro), BULLET)

    def test_numbered_items_are_bullets(self):
        items = "\n".join("%d. item" % i for i in range(1, 10))
        self.assertClean(page(distro="### Debian\n\n" + items))

    def test_paragraph_ends_at_a_bullet_without_a_blank_line(self):
        distro = "### Debian\n\n" + lines(5) + "\n- " + indented(
            lines(5), "  ")
        self.assertClean(page(distro=distro))

    def test_every_subsection_is_checked(self):
        distro = ("### Debian\n\n" + lines(9) + "\n\n### NixOS\n\n"
                  + lines(9))
        self.assertFlags(page(distro=distro), PARAGRAPH, PARAGRAPH)

    def test_distribution_status_heading_is_recognised(self):
        self.assertFlags(page(distro="### Debian\n\n" + lines(9),
                              heading="## Distribution status"),
                         PARAGRAPH)

    def test_h4_inside_distro_section_still_counts(self):
        distro = "### NixOS\n\n#### Flake users\n\n" + lines(9)
        self.assertFlags(page(distro=distro), PARAGRAPH)

    def test_table_intro_is_ignored(self):
        self.assertClean(page(intro=lines(20),
                              distro="### Debian\n\nshort"))

    def test_other_sections_are_ignored(self):
        self.assertClean(page(summary=lines(20), references=lines(20),
                              distro="### Debian\n\nshort"))

    def test_log_intro_prose_is_ignored(self):
        self.assertClean(page(log_intro=lines(20)))

    def test_backtick_fence_in_distro_section_is_ignored(self):
        distro = "### Debian\n\n```\n" + lines(20) + "\n```"
        self.assertClean(page(distro=distro))

    def test_tilde_fence_in_distro_section_is_ignored(self):
        distro = "### Debian\n\n~~~\n" + lines(20) + "\n~~~"
        self.assertClean(page(distro=distro))

    def test_heading_inside_a_fence_does_not_end_the_section(self):
        distro = ("### Debian\n\n```\n## not a heading\n```\n\n"
                  + lines(9))
        self.assertFlags(page(distro=distro), PARAGRAPH)

    def test_html_comment_is_ignored(self):
        distro = "### Debian\n\n<!--\n" + lines(20) + "\n-->"
        self.assertClean(page(distro=distro))

    def test_blockquote_is_exempt(self):
        quote = "\n".join("> quoted %d" % i for i in range(12))
        self.assertClean(page(distro="### Debian\n\n" + quote))

    # Verification log

    def test_long_lead_is_flagged(self):
        text = page(log="- **Debian** " + indented(lines(5), "  ")
                    + "\n  - one fact")
        found = self.assertFlags(text, LEAD)
        self.assertIn("_index.md:%d:" % line_of(text, "- **Debian** word 0"),
                      found[0])

    def test_four_line_lead_passes(self):
        self.assertClean(page(log="- **Debian** " + indented(lines(4), "  ")
                              + "\n  - one fact"))

    def test_lead_with_blank_line_before_sub_bullets(self):
        self.assertFlags(page(log="- **Debian** " + indented(lines(5), "  ")
                              + "\n\n  - one fact"), LEAD)

    def test_tab_indented_sub_bullet_counts_as_child(self):
        self.assertFlags(page(log="- **Debian** " + indented(lines(5), "  ")
                              + "\n\t- one fact"), LEAD)

    def test_long_sub_bullet_is_flagged(self):
        log = "- **Debian** (via x):\n  - " + indented(lines(7), "    ")
        self.assertFlags(page(log=log), SUB_BULLET)

    def test_six_line_sub_bullet_passes(self):
        log = "- **Debian** (via x):\n  - " + indented(lines(6), "    ")
        self.assertClean(page(log=log))

    def test_lazy_continuation_counts_toward_its_bullet(self):
        log = "- **Debian** (via x):\n  - " + indented(lines(7), "  ")
        self.assertFlags(page(log=log), SUB_BULLET)

    def test_loose_continuation_paragraph_counts_toward_its_bullet(self):
        log = ("- **Debian** (via x):\n  - " + indented(lines(4), "    ")
               + "\n\n    " + indented(lines(3), "    "))
        self.assertFlags(page(log=log), SUB_BULLET)

    def test_childless_entry_uses_the_sub_bullet_limit(self):
        self.assertClean(page(log="- " + indented(lines(6), "  ")))
        self.assertFlags(page(log="- " + indented(lines(7), "  ")), ENTRY)

    def test_third_level_bullets_are_counted_separately(self):
        log = ("- **Debian** (via x):\n  - " + indented(lines(5), "    ")
               + "\n    - " + indented(lines(5), "      "))
        self.assertClean(page(log=log))

    def test_fence_inside_a_sub_bullet_is_ignored(self):
        fenced = "\n".join("  - fake %d" % i for i in range(20))
        log = ("- **Debian** (via x):\n  - one fact\n  ```\n" + fenced
               + "\n  ```")
        self.assertClean(page(log=log))

    def test_every_offence_is_reported(self):
        distro = "### Debian\n\n" + lines(9) + "\n\n" + lines(10)
        log = "- **Debian** (via x):\n  - " + indented(lines(7), "    ")
        self.assertFlags(page(distro=distro, log=log),
                         PARAGRAPH, PARAGRAPH, SUB_BULLET)

    # Usage and input errors

    def test_help_exits_zero(self):
        result = self.run_script(["-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)

    def test_unknown_option_is_a_usage_error(self):
        result = self.run_script(["-x"])
        self.assertEqual(result.returncode, 2)

    def test_too_many_arguments_is_a_usage_error(self):
        result = self.run_script(["a", "b"])
        self.assertEqual(result.returncode, 2)

    def test_missing_file_is_an_input_error(self):
        result = self.run_script(["/nonexistent/_index.md"])
        self.assertEqual(result.returncode, 2)
        self.assertIn("check-shape:", result.stderr)

    def test_page_without_either_section_is_an_input_error(self):
        result = self.run_on("## Summary\n\n" + lines(20) + "\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("check-shape:", result.stderr)

    def test_invalid_utf8_is_an_input_error(self):
        result = self.run_on(None, raw=b"## Patch status\n\n\xff\xfe\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("check-shape:", result.stderr)

    def test_default_path_does_not_depend_on_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_script([], cwd=tmp)
        self.assertNotEqual(result.returncode, 2, result.stderr)

    # Via rows: a row whose Status note is "via `pkg`" mirrors the row
    # of that package under the same Distribution cell (distribution
    # and release).

    VIA = ": via row "

    def base_and_via(self, base_status="%s — DSA-1" % FIXED,
                     base_since="2026-10-23", via_status=None,
                     via_first="N/A", via_since="2026-10-23",
                     via_release="13 (trixie)", distro="Debian",
                     pkg="libzstd", marker="{.distros}"):
        if via_status is None:
            via_status = "%s — via `%s`" % (base_status.split(" — ")[0],
                                            pkg)
        return page(table=table(
            row(distro, "13 (trixie)", "libzstd", "1.1.0-2+deb13u1",
                "`1.1.0-2+deb13u1`", base_since, base_status),
            row(distro, via_release, "python3-zstd", "1.1.0-2+deb13u1",
                via_first, via_since, via_status),
            marker=marker))

    def test_consistent_via_row_passes(self):
        self.assertClean(self.base_and_via())

    def test_base_row_without_a_note_passes(self):
        self.assertClean(self.base_and_via(base_status=FIXED))

    def test_via_row_without_backticks_is_recognised(self):
        found = self.assertFlags(self.base_and_via(
            via_status="%s — via libzstd" % VULNERABLE), self.VIA)
        self.assertIn("status `%s` differs" % VULNERABLE, found[0])

    def test_via_row_with_a_differing_verdict_is_flagged(self):
        found = self.assertFlags(self.base_and_via(
            via_status="%s — via `libzstd`" % VULNERABLE), self.VIA)
        self.assertIn("status `%s` differs from the `libzstd` row's `%s`"
                      % (VULNERABLE, FIXED), found[0])

    def test_via_row_with_a_differing_fixed_since_is_flagged(self):
        found = self.assertFlags(self.base_and_via(
            via_since="2026-10-24"), self.VIA)
        self.assertIn("Fixed since", found[0])

    # A package fixed by a build of its own before it began linking
    # the library keeps that build as First fixed, and its own date.

    def test_fixed_via_row_may_keep_its_own_first_fixed(self):
        self.assertClean(self.base_and_via(
            via_first="`1.1.0-2+deb13u1`"))

    def test_own_first_fixed_frees_fixed_since(self):
        self.assertClean(self.base_and_via(
            via_first="`1.1.0-1`", via_since="2026-10-21"))

    def test_own_first_fixed_allows_no_fixed_since(self):
        self.assertClean(self.base_and_via(
            via_first="`1.1.0-1`", via_since="—"))

    def test_fixed_via_row_with_bare_text_first_fixed_is_flagged(self):
        found = self.assertFlags(self.base_and_via(
            via_first="1.1.0-2+deb13u1"), self.VIA)
        self.assertIn("First fixed is 1.1.0-2+deb13u1, expected N/A "
                      "or a version of its own in backticks", found[0])

    def test_backticked_placeholder_is_not_a_version_of_its_own(self):
        for cell in ("`N/A`", "`—`"):
            with self.subTest(cell=cell):
                found = self.assertFlags(self.base_and_via(
                    via_first=cell, via_since="2026-10-21"),
                    self.VIA, self.VIA)
                self.assertIn("Fixed since", found[0])
                self.assertIn("First fixed is %s, expected N/A or"
                              % cell, found[1])

    def test_differing_verdict_is_not_offered_a_version_of_its_own(self):
        found = self.assertFlags(self.base_and_via(
            via_status="%s — via `libzstd`" % VULNERABLE,
            via_first="`1.1.0-1`"), self.VIA, self.VIA)
        self.assertIn("status `", found[0])
        self.assertTrue(found[1].endswith(
            "First fixed is `1.1.0-1`, expected N/A"), found[1])

    def test_bare_text_first_fixed_still_needs_the_copied_date(self):
        found = self.assertFlags(self.base_and_via(
            via_first="1.1.0-1", via_since="2026-10-21"),
            self.VIA, self.VIA)
        self.assertIn("Fixed since", found[0])
        self.assertIn("First fixed", found[1])

    def test_unfixed_via_row_with_a_version_first_fixed_is_flagged(self):
        found = self.assertFlags(self.base_and_via(
            base_status=VULNERABLE, base_since="—",
            via_first="`1.1.0-1`", via_since="—"), self.VIA)
        self.assertTrue(found[0].endswith(
            "First fixed is `1.1.0-1`, expected —"), found[0])

    def test_unfixed_via_row_with_own_version_needs_no_date(self):
        found = self.assertFlags(self.base_and_via(
            base_status=VULNERABLE, base_since="—",
            via_first="`1.1.0-1`", via_since="2026-10-21"),
            self.VIA, self.VIA)
        self.assertIn("Fixed since", found[0])
        self.assertTrue(found[1].endswith("expected —"), found[1])

    def test_fixed_via_row_under_an_unfixed_library_owns_nothing(self):
        found = self.assertFlags(self.base_and_via(
            base_status=VULNERABLE, base_since="—",
            via_status="%s — via `libzstd`" % FIXED,
            via_first="`1.1.0-1`", via_since="2026-10-21"),
            self.VIA, self.VIA, self.VIA)
        for line, what in zip(found, ("status `", "Fixed since ",
                                      "First fixed is ")):
            self.assertIn(what, line)
        self.assertTrue(found[2].endswith("expected —"), found[2])

    def test_own_version_is_the_whole_cell_in_backticks(self):
        for cell in ("`1.1.0-1` (own build)", "`1.1.0-1` / `1.1.0-2`",
                     "``"):
            with self.subTest(cell=cell):
                found = self.assertFlags(self.base_and_via(
                    via_first=cell, via_since="2026-10-21"),
                    self.VIA, self.VIA)
                self.assertIn("Fixed since", found[0])
                self.assertIn("First fixed is ", found[1])

    def test_fixed_via_row_with_a_dash_first_fixed_is_flagged(self):
        found = self.assertFlags(self.base_and_via(via_first="—"),
                                 self.VIA)
        self.assertIn("First fixed is —, expected N/A", found[0])

    def test_unfixed_via_row_needs_first_fixed_dash(self):
        found = self.assertFlags(self.base_and_via(
            base_status=VULNERABLE, base_since="—",
            via_first="N/A", via_since="—"), self.VIA)
        self.assertIn("First fixed", found[0])

    def test_vulnerable_via_row_passes(self):
        self.assertClean(self.base_and_via(
            base_status=VULNERABLE, base_since="—",
            via_first="—", via_since="—"))

    def test_staged_via_row_passes(self):
        self.assertClean(self.base_and_via(
            base_status="%s — 1.2.1 on `staging`" % STAGED,
            base_since="—", via_first="—", via_since="—"))

    def test_via_row_whose_base_row_is_missing_is_flagged(self):
        found = self.assertFlags(self.base_and_via(pkg="zlib"),
                                 self.VIA)
        self.assertIn("zlib", found[0])

    def test_base_row_must_share_the_release(self):
        found = self.assertFlags(self.base_and_via(
            via_release="12 (bookworm)"), self.VIA)
        self.assertIn("no `libzstd` row", found[0])

    def test_base_row_must_share_the_distribution(self):
        text = page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                FIXED),
            row("NetBSD", "sid", "python3-zstd", "1", "N/A",
                "2026-10-25", "%s — via `libzstd`" % FIXED)))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("no `libzstd` row for NetBSD sid", found[0])

    def test_base_row_may_come_after_the_via_row(self):
        self.assertClean(page(table=table(
            row("Debian", "sid", "python3-zstd", "1", "N/A",
                "2026-10-25", "%s — via `zstd`" % FIXED),
            row("Debian", "sid", "zstd", "1", "`1`", "2026-10-25",
                FIXED))))

    def test_base_row_must_not_be_a_via_row(self):
        text = page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                FIXED),
            row("Debian", "sid", "python3-zstd", "1", "N/A",
                "2026-10-25", "%s — via `libzstd`" % FIXED),
            row("Debian", "sid", "rust-zstd", "1", "N/A",
                "2026-10-25", "%s — via `python3-zstd`" % FIXED)))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("`python3-zstd` row is itself a via row",
                      found[0])

    def test_self_referencing_via_row_is_flagged(self):
        found = self.assertFlags(self.base_and_via(pkg="python3-zstd"),
                                 self.VIA)
        self.assertIn("itself a via row", found[0])

    def test_base_row_in_another_distros_table_is_not_found(self):
        first = table(row("Debian", "sid", "libzstd", "1", "`1`",
                          "2026-10-25", FIXED))
        second = table(row("Debian", "sid", "python3-zstd", "1", "N/A",
                           "2026-10-25", "%s — via `libzstd`" % FIXED))
        found = self.assertFlags(page(table=first + "\n\n" + second),
                                 self.VIA)
        self.assertIn("no `libzstd` row", found[0])

    def test_malformed_via_note_is_flagged(self):
        for note in ("via `libzstd` (see prose)", "via  `libzstd`",
                     "via `libzstd", "via libzstd`", "Via `libzstd`",
                     "fixed via libzstd"):
            with self.subTest(note=note):
                found = self.assertFlags(self.base_and_via(
                    via_status="%s — %s" % (FIXED, note)), self.VIA)
                self.assertIn("is not of the form via `pkg`", found[0])

    def test_en_dash_before_a_via_note_is_flagged(self):
        found = self.assertFlags(self.base_and_via(
            via_status="%s – via `libzstd`" % FIXED), self.VIA)
        self.assertIn("is not of the form via `pkg`", found[0])

    def test_via_in_a_plain_note_is_left_alone_when_not_a_word(self):
        self.assertClean(page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                "%s — trivially so" % FIXED))))

    def test_short_row_in_a_distros_table_is_flagged(self):
        text = page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                FIXED),
            "| Debian sid | `python3-zstd` | `1` | N/A | 2026-10-25 |"))
        found = self.assertFlags(text, ": row has ")
        self.assertIn("row has 5 cells, expected 6", found[0])

    def test_row_without_outer_pipes_is_read(self):
        text = page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                FIXED),
            "Debian sid|`python3-zstd`|`1`|N/A|2026-10-24|"
            "%s — via `libzstd`" % FIXED))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("Fixed since 2026-10-24 differs", found[0])

    def test_indented_rows_still_form_the_table(self):
        text = page(table=table(
            row("Debian", "sid", "libzstd", "1", "`1`", "2026-10-25",
                FIXED),
            " " + row("Debian", "sid", "python3-zstd", "1", "N/A",
                      "2026-10-24", "%s — via `libzstd`" % FIXED)))
        self.assertFlags(text, self.VIA)

    def test_package_cell_without_backticks_is_not_a_package(self):
        text = page(table=table(
            "| Debian sid | libzstd | `1` | `1` | 2026-10-25 | %s |" % FIXED,
            row("Debian", "sid", "python3-zstd", "1", "N/A",
                "2026-10-25", "%s — via `libzstd`" % FIXED)))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("no `libzstd` row", found[0])

    def test_every_via_offence_is_reported(self):
        text = self.base_and_via(
            via_status="%s — via `libzstd`" % VULNERABLE,
            via_first="`x`", via_since="2026-10-24")
        found = self.assertFlags(text, self.VIA, self.VIA, self.VIA)
        where = ":%d: " % via_line(text)
        self.assertTrue(all(where in line for line in found), found)
        for line, what in zip(found, ("status `", "Fixed since ",
                                      "First fixed is ")):
            self.assertIn(what, line)

    NO_TABLE = ": no table of the page is directly followed by a "

    def test_page_without_a_distros_table_is_flagged(self):
        text = self.base_and_via(
            via_status="%s — via `libzstd`" % VULNERABLE, marker="")
        found = self.assertFlags(text, self.NO_TABLE)
        self.assertIn("_index.md:%d: " % line_of(text, "## Patch status"),
                      found[0])

    def test_marker_detached_from_its_table_is_flagged(self):
        self.assertFlags(self.base_and_via(marker="\n{.distros}"),
                         self.NO_TABLE)

    def test_unmarked_table_is_not_checked_beside_a_marked_one(self):
        self.assertClean(page(table=table(
            *self.pkgs("Debian", "sid", "zstd", "libzstd"), marker="")
            + "\n\n" + DEFAULT_TABLE))

    def test_page_without_a_distro_section_needs_no_table(self):
        text = page(table="").replace("## Patch status", "## Status")
        self.assertClean(text)

    def test_package_table_without_a_mirror_column_is_flagged(self):
        text = page(table=(
            "| Distribution | Package | Current version | First fixed "
            "| Fixed Since | Status |\n|---|---|---|---|---|---|\n"
            + row("Debian", "sid", "nodejs", "1", "—", "—",
                  "%s — via `zstd`" % VULNERABLE) + "\n{.distros}"))
        found = self.assertFlags(text, ": table has a Package column ")
        self.assertIn("no Fixed since column", found[0])
        self.assertIn("_index.md:%d: " % line_with(text, "Fixed Since"),
                      found[0])

    def test_via_offence_names_file_and_line(self):
        text = self.base_and_via(via_since="2026-10-24")
        found = self.assertFlags(text, self.VIA)
        self.assertTrue(found[0].startswith("/"), found[0])
        self.assertIn("_index.md:%d: " % via_line(text), found[0])

    def test_rows_without_a_via_note_are_not_checked(self):
        self.assertClean(page(table=table(
            row("Debian", "sid", "libzstd", "1", "—", "—", VULNERABLE),
            row("Debian", "sid", "nodejs", "2", "`2`", "2026-10-27",
                "%s — DSA-2" % FIXED))))

    def test_via_rows_are_checked_with_the_prose_budgets(self):
        distro = "### Debian\n\n" + lines(9)
        text = page(distro=distro, table=table(
            row("Debian", "sid", "libzstd", "1", "—", "—", VULNERABLE),
            row("Debian", "sid", "python3-zstd", "1", "—", "—",
                "%s — via `libzstd`" % FIXED)))
        self.assertFlags(text, self.VIA, PARAGRAPH)

    # Copy rows: a row whose Status note ends "built from `pkg`" is a
    # copy of that package's row under the same Distribution cell.

    COPY = ": copy row "

    def base_and_copy(self, version="1.5.7-1", first="`1.5.7-1`",
                      since="2026-11-24",
                      status="%s — DSA-1, built from `libzstd`" % FIXED,
                      release="13 (trixie)"):
        return page(table=table(
            row("Debian", "13 (trixie)", "libzstd", "1.5.7-1",
                "`1.5.7-1`", "2026-11-24", "%s — DSA-1" % FIXED),
            row("Debian", release, "zstd", version, first, since,
                status)))

    def test_consistent_copy_row_passes(self):
        self.assertClean(self.base_and_copy())

    def test_copy_row_of_a_row_without_a_note_passes(self):
        self.assertClean(page(table=table(
            row("Debian", "sid", "libzstd", "1", "—", "—", VULNERABLE),
            row("Debian", "sid", "zstd", "1", "—", "—",
                "%s — built from `libzstd`" % VULNERABLE))))

    def test_copy_row_with_a_differing_version_is_flagged(self):
        found = self.assertFlags(self.base_and_copy(version="1.5.7-2"),
                                 self.COPY)
        self.assertIn("Current version `1.5.7-2` differs from the "
                      "`libzstd` row's `1.5.7-1`", found[0])

    def test_copy_row_with_a_differing_first_fixed_is_flagged(self):
        found = self.assertFlags(self.base_and_copy(first="N/A"),
                                 self.COPY)
        self.assertIn("First fixed N/A differs", found[0])

    def test_copy_row_with_a_differing_fixed_since_is_flagged(self):
        found = self.assertFlags(self.base_and_copy(since="2026-11-25"),
                                 self.COPY)
        self.assertIn("Fixed since 2026-11-25 differs", found[0])

    def test_copy_row_with_a_differing_verdict_is_flagged(self):
        found = self.assertFlags(self.base_and_copy(
            status="%s — DSA-1, built from `libzstd`" % VULNERABLE),
            self.COPY)
        self.assertIn("status %s differs" % VULNERABLE, found[0])

    def test_copy_row_must_carry_the_base_rows_note(self):
        found = self.assertFlags(self.base_and_copy(
            status="%s — built from `libzstd`" % FIXED), self.COPY)
        self.assertIn("status note (none) differs from the `libzstd` "
                      "row's DSA-1", found[0])

    def test_copy_row_whose_base_row_is_missing_is_flagged(self):
        found = self.assertFlags(self.base_and_copy(
            release="12 (bookworm)"), self.COPY)
        self.assertIn("no `libzstd` row for Debian 12 (bookworm)",
                      found[0])

    def test_malformed_copy_note_is_flagged(self):
        for note in (", Built from `libzstd`", ", built from libzstd",
                     ", built from `libzstd` source",
                     " built from `libzstd`"):
            with self.subTest(note=note):
                found = self.assertFlags(self.base_and_copy(
                    status="%s — DSA-1%s" % (FIXED, note)), self.COPY)
                self.assertIn("does not end built from `pkg`", found[0])

    def test_copied_row_may_come_after_the_copy_row(self):
        self.assertClean(page(table=table(
            row("Debian", "sid", "abc", "1", "—", "—",
                "%s — built from `zstd`" % VULNERABLE),
            row("Debian", "sid", "zstd", "1", "—", "—", VULNERABLE))))

    def test_copy_of_a_via_row_is_flagged(self):
        self.assertFlags(page(table=table(
            row("Debian", "sid", "abc", "1", "—", "—",
                "%s — via `zstd`, built from `nodejs`" % VULNERABLE),
            row("Debian", "sid", "nodejs", "1", "—", "—",
                "%s — via `zstd`" % VULNERABLE),
            row("Debian", "sid", "zstd", "1", "—", "—", VULNERABLE))),
            self.VIA)

    def test_package_cell_with_trailing_text_is_not_the_package(self):
        text = page(table=table(
            "| FreeBSD `main` | `zstd` (base) | `1` | — | — | %s |"
            % VULNERABLE,
            "| FreeBSD `main` | `zzz` | `1` | — | — | %s — via `zstd` |"
            % VULNERABLE))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("no `zstd` row", found[0])

    def test_self_referencing_copy_row_is_flagged(self):
        found = self.assertFlags(page(table=table(
            row("Debian", "sid", "zstd", "1", "—", "—",
                "%s — built from `zstd`" % VULNERABLE))), self.COPY)
        self.assertIn("no `zstd` row", found[0])

    def test_copy_offence_names_the_copy_rows_line(self):
        text = self.base_and_copy(since="2026-11-25")
        found = self.assertFlags(text, self.COPY)
        where = next(i + 1 for i, line in enumerate(text.split("\n"))
                     if "| `zstd` |" in line)
        self.assertIn("_index.md:%d: " % where, found[0])

    # Order: the groups in the order table-groups lists them,
    # packages alphabetically within a distribution's release.

    ORDER = ": order: "

    def upstream(self, group, line="`1.x`"):
        return "| %s | %s | `1` | — | — | %s |" % (group, line,
                                                   VULNERABLE)

    def pkgs(self, distro, release, *names):
        return [row(distro, release, name, "1", "—", "—", VULNERABLE)
                for name in names]

    def test_sorted_table_passes(self):
        self.assertClean(page(table=table(
            self.upstream("zstd"),
            self.upstream("Chromium"),
            self.upstream("Node.js", "`26.x`"),
            self.upstream("Node.js", "`24.x`"),
            self.upstream("Python"),
            self.upstream("PHP"),
            *self.pkgs("Debian", "sid", "chromium", "libzstd", "zstd"),
            *self.pkgs("Debian", "12 (bookworm)", "libzstd"),
            *self.pkgs("FreeBSD", "`main`", "zstd"),
            *self.pkgs("FreeBSD ports", "`main`", "node24", "zstd"),
            *self.pkgs("NixOS", "`nixos-unstable`", "zstd"),
            *self.pkgs("nixpkgs", "`master` branch", "zstd"),
            *self.pkgs("OpenBSD ports", "`-current`", "zstd"),
            *self.pkgs("pkgsrc", "`pkgsrc-current`", "zstd"),
            *self.pkgs("Rocky Linux", "10", "zstd"))))

    def test_package_out_of_order_is_flagged(self):
        text = page(table=table(
            *self.pkgs("Debian", "sid", "libzstd", "chromium", "zstd")))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("Debian sid — package `chromium` sorts before "
                      "`libzstd`", found[0])
        where = next(i + 1 for i, line in enumerate(text.split("\n"))
                     if "`chromium`" in line)
        self.assertIn("_index.md:%d: " % where, found[0])

    def test_package_order_ignores_case(self):
        self.assertClean(page(table=table(*self.pkgs(
            "NixOS", "`nixos-unstable`", "phpExtensions.zstd",
            "PHPunit", "python3"))))

    def test_package_order_ignores_backticks(self):
        self.assertClean(page(table=table(
            *self.pkgs("FreeBSD", "`main`", "zstd"),
            "| FreeBSD `main` | `zstd` (base) | `1` | — | — | %s |"
            % VULNERABLE,
            *self.pkgs("FreeBSD", "`main`", "zstd-utils"))))

    def test_package_order_is_textual_not_numeric(self):
        self.assertClean(page(table=table(*self.pkgs(
            "pkgsrc", "`pkgsrc-current`", "mariadb1011-server",
            "mariadb114-server"))))
        self.assertFlags(page(table=table(*self.pkgs(
            "pkgsrc", "`pkgsrc-current`", "mariadb114-server",
            "mariadb1011-server"))), self.ORDER)

    def test_each_release_is_sorted_on_its_own(self):
        self.assertClean(page(table=table(
            *self.pkgs("Debian", "sid", "nodejs", "zstd"),
            *self.pkgs("Debian", "forky", "libzstd", "nodejs"))))

    def test_release_order_is_not_checked(self):
        self.assertClean(page(table=table(
            *self.pkgs("Debian", "12 (bookworm)", "libzstd"),
            *self.pkgs("Debian", "sid", "libzstd"))))

    def test_lines_of_an_upstream_group_are_not_sorted(self):
        self.assertClean(page(table=table(
            self.upstream("zstd"),
            self.upstream("MySQL", "`9.7` (LTS)"),
            self.upstream("MySQL", "`26.x` (innovation)"),
            self.upstream("MySQL", "`8.4` (LTS)"))))

    def test_first_listed_group_must_be_first(self):
        found = self.assertFlags(page(table=table(
            self.upstream("Chromium"),
            self.upstream("zstd"))), self.ORDER)
        self.assertIn("group zstd belongs before Chromium", found[0])

    def test_upstream_groups_out_of_order_are_flagged(self):
        text = page(table=table(
            self.upstream("zstd"),
            self.upstream("Node.js"),
            self.upstream("Chromium"),
            self.upstream("MySQL")))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("group Chromium belongs before Node.js", found[0])
        self.assertIn("_index.md:%d: " % line_with(text, "| Chromium |"),
                      found[0])

    def test_group_order_is_the_listed_one_not_alphabetical(self):
        self.assertClean(page(table=table(
            self.upstream("Python"), self.upstream("PHP"))))
        found = self.assertFlags(page(table=table(
            self.upstream("PHP"), self.upstream("Python"))), self.ORDER)
        self.assertIn("group Python belongs before PHP", found[0])

    def test_distributions_follow_the_listed_order_too(self):
        groups = groups_file(distributions=("NixOS", "Debian"))
        nixos = self.pkgs("NixOS", "26.05", "zstd")
        debian = self.pkgs("Debian", "sid", "zstd")
        self.assertClean(page(table=table(*nixos, *debian)),
                         groups=groups)
        found = self.assertFlags(page(table=table(*debian, *nixos)),
                                 self.ORDER, groups=groups)
        self.assertIn("group NixOS belongs before Debian", found[0])

    def test_upstream_group_after_a_distribution_is_flagged(self):
        found = self.assertFlags(page(table=table(
            self.upstream("zstd"),
            *self.pkgs("Debian", "sid", "libzstd"),
            self.upstream("Erlang/OTP"))), self.ORDER)
        self.assertIn("group Erlang/OTP belongs before Debian", found[0])

    def test_distributions_out_of_order_are_flagged(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("NetBSD", "`-current`", "zstd"),
            *self.pkgs("Debian", "sid", "libzstd"))), self.ORDER)
        self.assertIn("group Debian belongs before NetBSD", found[0])

    def test_ports_tree_is_a_group_of_its_own(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("FreeBSD ports", "`main`", "zstd"),
            *self.pkgs("FreeBSD", "`main`", "zstd"))), self.ORDER)
        self.assertIn("group FreeBSD belongs before FreeBSD ports",
                      found[0])

    def test_unlisted_group_is_flagged(self):
        text = page(table=table(
            self.upstream("zstd"),
            *self.pkgs("Debian", "sid", "libzstd"),
            *self.pkgs("Ubuntu", "26.04", "libzstd", "zstd")))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("Ubuntu 26.04 belongs to no group of table-groups",
                      found[0])
        self.assertIn("_index.md:%d: " % line_with(
            text, "| Ubuntu 26.04 | `libzstd` |"), found[0])

    def test_name_merely_starting_like_a_group_is_not_in_it(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("Debianish", "1", "zstd"))), self.ORDER)
        self.assertIn("Debianish 1 belongs to no group", found[0])
        self.assertClean(page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "NetBSD", "Debianish"))))

    def test_packages_of_an_unlisted_group_are_not_sorted(self):
        self.assertFlags(page(table=table(
            *self.pkgs("Ubuntu", "26.04", "zstd", "libzstd"))),
            self.ORDER)

    def test_split_distribution_is_flagged(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("Debian", "sid", "libzstd"),
            *self.pkgs("NetBSD", "`-current`", "zstd"),
            *self.pkgs("Debian", "forky", "libzstd"))), self.ORDER)
        self.assertIn("group Debian belongs before NetBSD", found[0])

    def test_rows_of_a_release_must_be_contiguous(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("Debian", "sid", "libzstd"),
            *self.pkgs("Debian", "forky", "libzstd"),
            *self.pkgs("Debian", "sid", "zstd"))), self.ORDER)
        self.assertIn("the rows of Debian sid are not contiguous",
                      found[0])

    def test_package_order_ignores_markup(self):
        cells = ("`alpha`", "**beta**", "[gamma][g]", "[`delta`](x) y")
        rows = ["| Debian sid | %s | `1` | — | — | %s |" % (
            cell, VULNERABLE) for cell in cells]
        found = self.assertFlags(page(table=table(*rows)), self.ORDER)
        self.assertIn("package [`delta`](x) y sorts before [gamma][g]",
                      found[0])
        self.assertClean(page(table=table(*rows[:3])))

    def test_first_column_named_package_is_still_the_distribution(self):
        self.assertClean(page(
            table="| Package | Status |\n|---|---|\n"
            "| Debian sid | x |\n| Debian forky | y |\n{.distros}"))

    # Tables of other shapes: the kernel trackers' has a Release
    # column and no Package column.

    KERNEL = ("| Distribution | Release | Current kernel | First fixed "
              "| Fixed since | Status |\n|---|---|---|---|---|---|")
    KERNEL_GROUPS = groups_file(
        upstream=("Linux kernel",),
        distributions=("Debian", "Proxmox VE", "NixOS", "Rocky Linux"))

    def kernel(self, *rows):
        return "\n".join((self.KERNEL,) + tuple(
            "| %s | %s | 6.1 | — | — | %s |" % (distro, release, status)
            for distro, release, status in rows) + ("{.distros}",))

    def test_sorted_kernel_table_passes(self):
        self.assertClean(page(table=self.kernel(
            ("Linux kernel", "mainline", VULNERABLE),
            ("Linux kernel", "6.12.x", VULNERABLE),
            ("Debian", "sid (unstable)", VULNERABLE),
            ("Debian", "13 (trixie)", VULNERABLE),
            ("Proxmox VE", "9 (default)", VULNERABLE),
            ("NixOS", "Unstable", VULNERABLE),
            ("NixOS", "26.05", VULNERABLE),
            ("Rocky Linux", "10", VULNERABLE))),
            groups=self.KERNEL_GROUPS)

    def test_kernel_table_groups_out_of_order_are_flagged(self):
        found = self.assertFlags(page(table=self.kernel(
            ("Linux kernel", "mainline", VULNERABLE),
            ("NixOS", "Unstable", VULNERABLE),
            ("Proxmox VE", "9 (default)", VULNERABLE))),
            self.ORDER, groups=self.KERNEL_GROUPS)
        self.assertIn("group Proxmox VE belongs before NixOS", found[0])

    def test_kernel_table_rows_must_be_contiguous(self):
        found = self.assertFlags(page(table=self.kernel(
            ("Debian", "sid (unstable)", VULNERABLE),
            ("NixOS", "Unstable", VULNERABLE),
            ("Debian", "13 (trixie)", VULNERABLE))),
            self.ORDER, groups=self.KERNEL_GROUPS)
        self.assertIn("the rows of Debian are not contiguous", found[0])

    def test_releases_of_a_kernel_table_are_not_sorted(self):
        self.assertClean(page(table=self.kernel(
            ("Debian", "sid (unstable)", VULNERABLE),
            ("Debian", "13 (trixie)", VULNERABLE),
            ("Debian", "forky (testing)", VULNERABLE))),
            groups=self.KERNEL_GROUPS)

    def test_table_without_a_package_column_has_no_mirror_rows(self):
        self.assertClean(page(table=self.kernel(
            ("Debian", "sid (unstable)",
             "%s — via `linux`" % VULNERABLE),
            ("Debian", "13 (trixie)",
             "%s — fixed via DSA-1, built from 6.1" % FIXED))),
            groups=self.KERNEL_GROUPS)

    def test_short_row_of_a_kernel_table_is_flagged(self):
        text = page(table=self.kernel(
            ("Debian", "sid (unstable)", VULNERABLE))
            .replace("{.distros}", "| Debian | 12 | 6.1 |\n{.distros}"))
        found = self.assertFlags(text, ": row has ",
                                 groups=self.KERNEL_GROUPS)
        self.assertIn("row has 3 cells, expected 6", found[0])

    def test_cell_count_follows_the_header(self):
        header = ("| Distribution | Release | Kernel | Status |\n"
                  "|---|---|---|---|\n")
        self.assertClean(page(
            table=header + "| Debian | sid | 6.1 | x |\n{.distros}"))
        found = self.assertFlags(page(
            table=header + "| Debian | sid | 6.1 | x | y | z |\n"
            "{.distros}"), ": row has ")
        self.assertIn("row has 6 cells, expected 4", found[0])

    RELEASED = ("| Distribution | Release | Package | Current version "
                "| First fixed | Fixed since | Status |\n"
                "|---|---|---|---|---|---|---|")

    def released(self, *rows):
        return "\n".join((self.RELEASED,) + tuple(
            "| %s | %s | `%s` | `1` | %s | %s | %s |" % r
            for r in rows) + ("{.distros}",))

    def test_package_scope_is_every_cell_left_of_the_package(self):
        self.assertClean(page(table=self.released(
            ("Debian", "sid", "nodejs", "—", "—", VULNERABLE),
            ("Debian", "sid", "zstd", "—", "—", VULNERABLE),
            ("Debian", "forky", "libzstd", "—", "—", VULNERABLE))))
        found = self.assertFlags(page(table=self.released(
            ("Debian", "sid", "zstd", "—", "—", VULNERABLE),
            ("Debian", "sid", "nodejs", "—", "—", VULNERABLE))),
            self.ORDER)
        self.assertIn("Debian sid — package `nodejs` sorts before "
                      "`zstd`", found[0])

    def test_via_row_mirrors_the_row_of_its_own_release(self):
        text = page(table=self.released(
            ("Debian", "forky", "nodejs", "—", "—",
             "%s — via `zstd`" % VULNERABLE),
            ("Debian", "sid", "zstd", "—", "—", VULNERABLE)))
        found = self.assertFlags(text, self.VIA)
        self.assertIn("no `zstd` row for Debian forky", found[0])
        self.assertClean(page(table=self.released(
            ("Debian", "sid", "nodejs", "N/A", "2026-11-24",
             "%s — via `zstd`" % FIXED),
            ("Debian", "sid", "zstd", "`1`", "2026-11-24", FIXED))))

    # The table-groups file

    def assertRefused(self, groups, message):
        result = self.run_on(page(), groups=groups)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertIn(message, result.stderr)

    def test_missing_groups_file_is_an_input_error(self):
        self.assertRefused(False, "table-groups: ")

    def test_groups_file_without_groups_is_an_input_error(self):
        self.assertRefused("# Nothing.\n\n", "no groups")

    def test_unknown_kind_of_group_is_an_input_error(self):
        self.assertRefused("upstream zstd\ndistro Debian\n",
                           "table-groups:2: expected")

    def test_group_without_a_name_is_an_input_error(self):
        self.assertRefused("upstream\n", "table-groups:1: expected")

    def test_group_listed_twice_is_an_input_error(self):
        self.assertRefused("upstream zstd\ndistribution Debian\n"
                           "distribution Debian\n",
                           "table-groups:3: Debian is listed twice")

    def test_upstream_group_listed_after_a_distribution_is_refused(self):
        self.assertRefused("distribution Debian\nupstream zstd\n",
                           "table-groups:2: upstream group zstd follows")

    def test_groups_file_that_is_not_utf8_is_an_input_error(self):
        self.assertRefused(b"upstream zstd\ndistribution D\xe9bian\n",
                           "not UTF-8")

    def test_groups_file_may_start_with_a_byte_order_mark(self):
        self.assertClean(
            page(table=table(*self.pkgs("Debian", "sid", "zstd"))),
            groups=b"\xef\xbb\xbf# One.\r\ndistribution Debian\r\n")

    def test_groups_file_separates_on_any_blanks(self):
        self.assertClean(
            page(table=table(*self.pkgs("Rocky Linux", "10", "zstd"))),
            groups="distribution\tRocky   Linux\n")

    def test_groups_file_may_indent_and_comment(self):
        self.assertClean(
            page(table=table(*self.pkgs("Debian", "sid", "zstd"))),
            groups="# One.\n\n  distribution   Debian  \n\t# Two.\n")

    def test_group_name_may_hold_spaces(self):
        found = self.assertFlags(page(table=table(
            *self.pkgs("Rocky Linux", "10", "zstd"),
            *self.pkgs("OpenBSD ports", "`-current`", "zstd"))),
            self.ORDER)
        self.assertIn("group OpenBSD ports belongs before Rocky Linux",
                      found[0])

    def advisories(self, *names):
        return "## Advisories\n\n" + "\n".join(
            ["| Package | Vulnerable | Fixed in | Source |",
             "|---|---|---|---|"]
            + ["| %s | x | — | — |" % name for name in names])

    def test_sorted_advisories_pass(self):
        self.assertClean(page(references=self.advisories(
            "zstd (C library)", "Chromium", "Erlang/OTP 28 and 29",
            "MariaDB", "Python `zstandard`", "Python `zstd`",
            "PHP `zstd` extension")))

    def test_advisories_out_of_order_are_flagged(self):
        text = page(references=self.advisories(
            "zstd (C library)", "Node.js", "Chromium"))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("advisory row Chromium belongs before Node.js",
                      found[0])
        self.assertIn("_index.md:%d: " % line_with(text, "| Chromium |"),
                      found[0])

    def test_first_listed_advisory_must_be_first(self):
        found = self.assertFlags(page(references=self.advisories(
            "Chromium", "zstd (C library)")), self.ORDER)
        self.assertIn("advisory row zstd (C library) belongs before "
                      "Chromium", found[0])

    def test_advisory_order_ignores_case(self):
        self.assertClean(page(references=self.advisories(
            "ZSTD", "mercurial", "MySQL", "node.js")))
        self.assertFlags(page(references=self.advisories(
            "node.js", "mercurial")), self.ORDER)

    def test_advisory_rows_naming_no_group_are_not_sorted(self):
        self.assertClean(page(references=self.advisories(
            "zstd", "nginx", "Chromium", "Apache", "Node.js")))

    def test_advisories_scan_stops_at_the_next_section(self):
        self.assertClean(page(references="## Advisories\n\nNone.\n\n"
                              "## Other\n\n| Name | x |\n|---|---|\n"
                              "| Node.js | 1 |\n| Chromium | 2 |"))

    def test_advisory_order_ignores_markup(self):
        self.assertClean(page(references=self.advisories(
            "`zstd`", "Mercurial", "**MySQL**", "[Node.js][n]",
            "PHP `zstd` extension")))
        self.assertFlags(page(references=self.advisories(
            "**MySQL**", "`zstd`")), self.ORDER)
        for link in ("[Node.js][n]", "[Node.js](https://x/y)",
                     "[Node.js]"):
            with self.subTest(link=link):
                self.assertFlags(page(references=self.advisories(
                    link, "Chromium")), self.ORDER)

    def test_advisory_naming_several_is_sorted_by_the_first(self):
        found = self.assertFlags(page(references=self.advisories(
            "MariaDB", "Firefox, Thunderbird")), self.ORDER)
        self.assertIn("advisory row Firefox, Thunderbird belongs "
                      "before MariaDB", found[0])

    def test_advisory_row_without_outer_pipes_is_read(self):
        text = page(references=self.advisories("zstd", "Node.js")
                    + "\nChromium | x | — | —")
        self.assertFlags(text, self.ORDER)

    def test_tables_of_other_sections_are_not_sorted(self):
        self.assertClean(page(summary="See Advisories below.\n\n"
                              "| Field | Value |\n|---|---|\n"
                              "| Node.js | x |\n| Chromium | y |"))

    def test_headings_and_bullets_elsewhere_are_not_sorted(self):
        self.assertClean(page(
            summary="### NetBSD\n\nText.\n\n### Debian\n\nText.",
            references="- **NetBSD** x\n- **Debian** y",
            distro="- **NetBSD** x\n- **Debian** y\n\n"
            "### NetBSD\n\n#### Debian\n\nText."))

    def test_sorted_sections_pass(self):
        self.assertClean(page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "zstd", "Software that bundles zstd", "Debian",
                "FreeBSD", "FreeBSD ports", "NetBSD", "NixOS",
                "OpenBSD ports", "pkgsrc", "Rocky Linux",
                "Linux kernel and other copies"))))

    def test_sections_out_of_order_are_flagged(self):
        text = page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "zstd", "Debian", "NetBSD", "FreeBSD")))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("_index.md:%d: " % line_of(text, "### FreeBSD"),
                      found[0])
        self.assertIn("section FreeBSD belongs before NetBSD", found[0])

    def test_upstream_section_after_a_distribution_is_flagged(self):
        found = self.assertFlags(page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "Debian", "zstd"))), self.ORDER)
        self.assertIn("section zstd belongs before Debian", found[0])

    def test_sections_follow_the_listed_order(self):
        groups = groups_file(distributions=("NixOS", "Debian"))
        text = "\n\n".join("### %s\n\nText." % name for name in (
            "NixOS", "Debian"))
        self.assertClean(page(distro=text), groups=groups)
        self.assertFlags(page(distro=text), self.ORDER)

    def test_section_with_a_longer_title_is_still_sorted(self):
        found = self.assertFlags(page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "NixOS and nixpkgs", "NetBSD"))), self.ORDER)
        self.assertIn("section NetBSD belongs before NixOS", found[0])

    def test_sections_of_one_group_may_come_in_any_order(self):
        self.assertClean(page(distro="\n\n".join(
            "### %s\n\nText." % name for name in (
                "NixOS and nixpkgs", "NixOS"))))

    def log_entries(self, *names):
        return "\n".join("- **%s** (source):\n  - A fact." % name
                         for name in names)

    def test_sorted_log_passes(self):
        self.assertClean(page(log=self.log_entries(
            "zstd", "CVE record", "NVD", "Red Hat", "Chromium",
            "Firefox and Thunderbird", "MariaDB", "PHP extension",
            "Debian", "FreeBSD base", "FreeBSD ports", "NetBSD",
            "Rocky Linux", "Linux kernel")))

    def test_upstream_log_entries_out_of_order_are_flagged(self):
        text = page(log=self.log_entries(
            "zstd", "MariaDB", "Firefox and Thunderbird"))
        found = self.assertFlags(text, self.ORDER)
        self.assertIn("log entry Firefox belongs before MariaDB",
                      found[0])
        self.assertIn("_index.md:%d: " % line_of(
            text, "- **Firefox and Thunderbird** (source):"), found[0])

    def test_first_listed_log_entry_after_another_is_flagged(self):
        found = self.assertFlags(page(
            log=self.log_entries("Chromium", "zstd")), self.ORDER)
        self.assertIn("log entry zstd belongs before Chromium", found[0])

    def test_upstream_log_entry_after_a_distribution_is_flagged(self):
        found = self.assertFlags(page(
            log=self.log_entries("Debian", "zstd")), self.ORDER)
        self.assertIn("log entry zstd belongs before Debian", found[0])

    def test_log_entries_with_other_bullet_marks_are_read(self):
        for mark in "*+":
            with self.subTest(mark=mark):
                self.assertFlags(page(log="%s **pkgsrc** x\n"
                                      "%s **Debian** y" % (mark, mark)),
                                 self.ORDER)

    def test_log_entry_named_after_a_source_is_its_groups(self):
        found = self.assertFlags(page(log=self.log_entries(
            "pkgsrc", "NixOS security tracker")), self.ORDER)
        self.assertIn("log entry NixOS belongs before pkgsrc", found[0])

    def test_log_lead_with_punctuation_in_the_bold_is_read(self):
        self.assertFlags(page(
            log="- **pkgsrc:** x\n- **Debian:** y"), self.ORDER)

    def test_distribution_log_entries_out_of_order_are_flagged(self):
        found = self.assertFlags(page(log=self.log_entries(
            "Debian", "pkgsrc", "FreeBSD ports")), self.ORDER)
        self.assertIn("log entry FreeBSD ports belongs before pkgsrc",
                      found[0])

    def test_log_entries_follow_the_listed_order(self):
        groups = groups_file(distributions=("NixOS", "Debian"))
        log = self.log_entries("NixOS", "Debian")
        self.assertClean(page(log=log), groups=groups)
        self.assertFlags(page(log=log), self.ORDER)

    def test_log_entries_of_one_group_may_come_in_any_order(self):
        self.assertClean(page(log=self.log_entries(
            "Debian LTS", "Debian", "NetBSD")))

    def test_log_entry_belongs_to_the_longest_matching_group(self):
        groups = groups_file(upstream=("zstd", "Firefox", "Firefox ESR"))
        found = self.assertFlags(page(log=self.log_entries(
            "Firefox ESR 153", "Firefox and Thunderbird")), self.ORDER,
            groups=groups)
        self.assertIn("log entry Firefox belongs before Firefox ESR",
                      found[0])

    def test_log_entries_naming_no_group_are_not_sorted(self):
        self.assertClean(page(log=self.log_entries(
            "zstd", "SUSE", "NVD", "Chromium", "Linux kernel",
            "Debian")))

    def test_log_sub_bullets_are_not_sorted(self):
        self.assertClean(page(log="- **Debian** (source):\n"
                              "  - **NetBSD** fact.\n"
                              "  - **Debian** fact."))

    # The tracker itself

    def test_this_tracker_is_within_budget(self):
        result = self.run_script([PAGE])
        self.assertEqual(result.returncode, 0,
                         "\n" + result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
