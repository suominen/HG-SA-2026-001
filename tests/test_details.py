"""Tests for site/layouts/shortcodes/details.html, the collapsed log.

The shortcode renders its inner Markdown itself, with
`.Page.RenderString`, because Goldmark `unsafe` is off and a raw
`<details>` in the page would be stripped. A string rendered that way
is a document of its own: it does not see the page's link reference
definitions (`[id]: url` lines, kept at the end of the tracker), so a
`[text][id]` link inside the block used to come out as literal text.
The shortcode now appends the page's definitions to the block before
rendering it. These tests build a minimal Hugo site around the
shortcode and read the HTML it emits.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SHORTCODE = os.path.join(HERE, os.pardir, "site", "layouts", "shortcodes",
                         "details.html")

CONFIG = """\
baseURL = "https://example.invalid/"
enableEmoji = true
disableKinds = ["taxonomy", "term", "rss", "sitemap", "robotsTXT", "404"]
"""

HOME = "<!doctype html><title>{{ .Title }}</title>\n{{ .Content }}\n"

FRONT = "---\ntitle: T\n---\n\n"


@unittest.skipUnless(shutil.which("hugo"), "hugo is not installed")
class DetailsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="details-test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.site = os.path.join(self.tmp, "site")
        os.makedirs(os.path.join(self.site, "content"))
        os.makedirs(os.path.join(self.site, "layouts", "shortcodes"))
        shutil.copy(SHORTCODE,
                    os.path.join(self.site, "layouts", "shortcodes"))
        with open(os.path.join(self.site, "hugo.toml"), "w") as f:
            f.write(CONFIG)
        with open(os.path.join(self.site, "layouts", "home.html"), "w") as f:
            f.write(HOME)

    def render(self, body):
        """Build a page holding BODY; return the HTML of its content."""
        with open(os.path.join(self.site, "content", "_index.md"), "w") as f:
            f.write(FRONT + body)
        public = os.path.join(self.tmp, "public")
        # Hugo maps HUGO_* variables onto its config; keep the host's
        # out of the build.
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("HUGO_")}
        env["HUGO_CACHEDIR"] = os.path.join(self.tmp, "cache")
        result = subprocess.run(
            ["hugo", "--quiet", "--source", self.site,
             "--destination", public],
            capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(os.path.join(public, "index.html")) as f:
            return f.read()

    def test_reference_link_inside_the_block_resolves(self):
        html = self.render(
            "Visible [outside][ref] link.\n\n"
            '{{< details summary="Log" >}}\n'
            "- inside [see][ref]\n"
            "{{< /details >}}\n\n"
            "[ref]:       https://example.invalid/ref\n")
        self.assertEqual(html.count('<a href="https://example.invalid/ref">'),
                         2)
        self.assertIn('<a href="https://example.invalid/ref">see</a>', html)
        self.assertNotIn("][ref]", html)

    def test_definition_used_only_inside_the_block_resolves(self):
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- [only here][inner]\n"
            "{{< /details >}}\n\n"
            '[inner]:\thttps://example.invalid/inner "The title"\n')
        self.assertIn(
            '<a href="https://example.invalid/inner" title="The title">'
            "only here</a>", html)
        self.assertNotIn("[inner]", html)

    def test_definitions_do_not_leak_into_the_output(self):
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- a [link][ref]\n"
            "{{< /details >}}\n\n"
            "[ref]: https://example.invalid/ref\n"
            "[unused]: https://example.invalid/unused\n")
        self.assertIn('<a href="https://example.invalid/ref">link</a>', html)
        self.assertNotIn("[ref]:", html)
        self.assertNotIn("unused", html)
        self.assertNotIn("example.invalid/ref</", html)

    def test_definitions_repeated_inside_the_block_still_render(self):
        # The trackers seeded before the fix repeat their definitions
        # inside the block; the duplicate must not break the link.
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- a [link][ref]\n\n"
            "[ref]: https://example.invalid/ref\n"
            "{{< /details >}}\n\n"
            "[ref]: https://example.invalid/ref\n")
        self.assertIn('<a href="https://example.invalid/ref">link</a>', html)
        self.assertNotIn("[ref]", html)

    def test_malformed_look_alike_in_a_code_fence_is_harmless(self):
        # A recipe block may hold a line shaped like a definition but
        # not valid as one (here a destination followed by a bare
        # word); it must neither break the real definitions nor leak
        # as text.
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- a [link][ref]\n\n"
            "```\n"
            "[foo]: bar baz\n"
            "```\n"
            "{{< /details >}}\n\n"
            "[ref]: https://example.invalid/ref\n")
        self.assertIn('<a href="https://example.invalid/ref">link</a>', html)
        self.assertEqual(html.count("[foo]: bar baz"), 1)
        self.assertNotIn("[ref]", html)

    def test_well_formed_definition_in_a_code_fence_is_collected(self):
        # The shortcode reads the raw page and knows nothing of code
        # fences: a valid one-line definition inside one is collected
        # like any other. It shows once, as code, and the copy
        # appended to the block is consumed as a definition.
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- a [link][ref] and a [fenced][foo] one\n\n"
            "```\n"
            "[foo]: https://example.invalid/foo\n"
            "```\n"
            "{{< /details >}}\n\n"
            "[ref]: https://example.invalid/ref\n")
        self.assertIn('<a href="https://example.invalid/ref">link</a>', html)
        self.assertIn('<a href="https://example.invalid/foo">fenced</a>',
                      html)
        self.assertEqual(html.count("[foo]: https://example.invalid/foo"), 1)
        self.assertIn("<code>[foo]: https://example.invalid/foo", html)
        self.assertNotIn("[ref]", html)

    def test_fence_definition_ahead_of_the_real_one_shadows_it_in_the_block(
            self):
        # A known limit, recorded rather than wanted: of two
        # definitions of one label the first wins, so a fenced one
        # ahead of the real one takes over inside the block. The page
        # outside never sees the fenced one and keeps the real target.
        html = self.render(
            "An [outside][ref] link.\n\n"
            '{{< details summary="Log" >}}\n'
            "- an [inside][ref] link\n\n"
            "```\n"
            "[ref]: https://example.invalid/fence\n"
            "```\n"
            "{{< /details >}}\n\n"
            "[ref]: https://example.invalid/ref\n")
        self.assertIn('<a href="https://example.invalid/ref">outside</a>',
                      html)
        self.assertIn('<a href="https://example.invalid/fence">inside</a>',
                      html)

    def test_unclosed_bracket_line_does_not_leak_into_the_block(self):
        # A label stays on one line. A line that only opens a bracket
        # must not match on through the following lines, blank ones
        # included, to the `]: url` of a later definition: that would
        # put the line into the block as text. No `]` may stand
        # between the two here, or the runaway match stops at it and
        # the test proves nothing.
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- inside [see][ref]\n"
            "{{< /details >}}\n\n"
            "[unclosed bracket text\n\n"
            "[ref]: https://example.invalid/ref\n")
        self.assertIn('<a href="https://example.invalid/ref">see</a>', html)
        self.assertEqual(html.count("unclosed bracket text"), 1)
        self.assertNotIn("][ref]", html)

    def test_unclosed_title_does_not_swallow_the_following_lines(self):
        # A title stays on one line too. A line that opens a title
        # and never closes it must not match on to a later line
        # ending in the closing delimiter, taking the paragraphs
        # between into the block.
        for opener, closer in (('"', '"'), ("'", "'"), ("(", ")")):
            with self.subTest(opener=opener):
                html = self.render(
                    '{{< details summary="Log" >}}\n'
                    "- inside [see][ref]\n"
                    "{{< /details >}}\n\n"
                    "[ref]: https://example.invalid/ref\n"
                    "[open]: https://example.invalid/open "
                    + opener + "begun\n\n"
                    "stray paragraph text\n\n"
                    "the end " + closer + "\n")
                self.assertIn(
                    '<a href="https://example.invalid/ref">see</a>', html)
                self.assertEqual(html.count("stray paragraph text"), 1)

    def test_other_definition_shapes_resolve(self):
        html = self.render(
            '{{< details summary="Log" >}}\n'
            "- [tight][a], [bracket][b\\]c], [single][d], [paren][e]\n"
            "{{< /details >}}\n\n"
            "[a]:https://example.invalid/a\n"
            "[b\\]c]: https://example.invalid/b\n"
            "[d]: https://example.invalid/d 'Single'\n"
            "[e]: https://example.invalid/e (Paren)\n")
        self.assertIn('<a href="https://example.invalid/a">tight</a>', html)
        self.assertIn('<a href="https://example.invalid/b">bracket</a>', html)
        self.assertIn('<a href="https://example.invalid/d" title="Single">'
                      "single</a>", html)
        self.assertIn('<a href="https://example.invalid/e" title="Paren">'
                      "paren</a>", html)

    def test_block_without_definitions_renders(self):
        html = self.render(
            '{{< details summary="Log" open="true" >}}\n'
            "#### Heading\n\n"
            "- `:x:` stays, :x: renders\n"
            "{{< /details >}}\n")
        self.assertIn("<details open>", html)
        self.assertIn("<summary>Log</summary>", html)
        self.assertIn("<h4", html)
        self.assertIn("<code>:x:</code>", html)
        self.assertIn("&#x274c;", html)

    def test_summary_defaults(self):
        html = self.render("{{< details >}}\ntext\n{{< /details >}}\n")
        self.assertIn("<details>", html)
        self.assertIn("<summary>Details</summary>", html)
        self.assertIn("<p>text</p>", html)


if __name__ == "__main__":
    unittest.main()
