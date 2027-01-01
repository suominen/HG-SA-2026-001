# HG-SA-2026-001 Tracking — Claude Code Context

This repository contains a living tracking document for the four
Mercurial vulnerabilities fixed by **Mercurial 7.2.6**, published
2026-12-03 — the only fixed upstream release. The tracker is named
after **HG-SA-2026-001**, the first of the four advisory ids the
Mercurial project assigned; none of them had a CVE id at seed. The
four, as the release notes state them:

| Advisory | Title (short) | Affected |
|---|---|---|
| HG-SA-2026-001 | Arbitrary code execution via `hg archive` and others (`.hg` paths, symlink writes) | all versions before 7.2.6 |
| HG-SA-2026-002 | Integrity check bypass through cache poisoning when unbundling | 7.1 (`e5f96573f1ed`) to 7.2.5 |
| HG-SA-2026-003 | Writing through a symlink during a parallel update | 2.6 to 7.2.5 |
| HG-SA-2026-004 | Configuration injection through a malformed `.hgsub`, and clone / share paths | all versions before 7.2.6 |

The sources are the 7.2.6 section of the release notes
(<https://www.mercurial-scm.org/relnotes/7.2.html>) for each bug's
description, affected versions, workarounds and credit; the security
page (<https://www.mercurial-scm.org/security.html>) for the index,
with its CVE column; and the 7.2.6 announcement
(<https://www.mercurial-scm.org/news/2026/0009-release-7.2.6>) for
who is exposed and the `web.archivesubrepos` warning, which only the
announcement carries. A shorter version went to oss-security, without
that warning.

State impact as the sources state it: together the four allow
arbitrary code execution on clients and remote code execution on
servers that untrusted people can push to; each needs data crafted by
an attacker. The project publishes no CVSS score — don't invent one,
and say "critical" only as the project's own word for the release.
Don't claim a public exploit or in-the-wild use until a source does.

The rendered site is published at <https://kimmo.cloud/HG-SA-2026-001/>.

This is a package tracker. It was seeded from the Git security-release
tracker (`~/src/CVE-2026-111760`) for its several-advisories shape,
with the FreeBSD and OpenBSD ports helpers and recipes from the zstd
tracker (`~/src/CVE-2026-124851`), which follows the same Mercurial
packages for HG-SA-2026-005. One *Patch status* table with live
*Current version*, and a verdict keyed on every applicable advisory.

## Your task

This tracker was archived on 2027-01-01 — it is no longer updated.
Upstream Mercurial, Debian sid, forky and trixie, FreeBSD ports,
OpenBSD ports, pkgsrc, and every NixOS 26.11 and unstable channel and
branch ship a fixed Mercurial. The rows left `:x:` were frozen as
they stood:

- **Debian 12 (bookworm)**: HG-SA-2026-001, HG-SA-2026-003 and
  HG-SA-2026-004 were still open on the security tracker, with no
  security upload. The user decided to stop waiting for it; the page
  points readers at the security tracker.
- **NixOS 26.05** (`nixos-26.05`, `nixos-26.05-small`, the
  `release-26.05` branch): end of life on 2026-12-31 on the 7.1
  series, with no backport on the branch or its staging branches.

None of the four advisories had a CVE id at the archive.

The auto-update (unit symlink, transcripts, worktree, `auto-update`
branch) has been torn down; do not resume routine updates, and read
the recipes below as history. If a genuinely new fact surfaces (a CVE
assignment, a Debian DLA for bookworm), edit
`site/content/_index.md`, rebuild with `make build`, and publish with
`make dist` — publishing is externally visible, so ask first — but
the default state is frozen.

The retirement followed `~/src/cve-tracker-template/LIFECYCLE.md`
§ "Retiring a tracker" — the playbook for retiring (archiving) any of
these trackers.

## Repo layout

```
.
├── site/                                        # Hugo project
│   ├── content/_index.md                        # the tracker — single source of truth
│   ├── hugo.toml                                # config (subpath baseURL — don't break)
│   ├── assets/css/extended/custom.css           # CSS overrides (PaperMod extension point)
│   ├── assets/hg-sa-2026-001-tracker.svg        # social-banner source (rasterised by `make banner`)
│   ├── static/hg-sa-2026-001-tracker.png        # rendered OpenGraph banner (committed)
│   ├── layouts/partials/post_meta.html          # overrides PaperMod: adds labels + lastmod
│   ├── layouts/partials/extend_footer.html      # client-side table grouping + status tagging + code-copy
│   ├── layouts/shortcodes/details.html          # collapsible-section shortcode (verification log)
│   └── go.mod, go.sum                           # Hugo Modules — pulls PaperMod theme
├── scripts/                                     # auto-update agent: prompt + driver + lookups
│   ├── auto-update                              # wrapper the sweep's service runs
│   ├── auto-update-prompt.txt                   # prompt fed to headless Claude
│   ├── debian-versions                          # per-suite mercurial versions + changelog ids
│   ├── freebsd-ports-versions                   # pkg info versions on main and the quarterly branch
│   ├── nixos-first-shipped                      # dates a channel's flip (see below)
│   ├── nixpkgs-versions                         # channel pins + ids the package directory names
│   ├── openbsd-ports-versions                   # the -current port's version + ids patches/ names
│   ├── pkgsrc-versions                          # patch state (prints `?` for the py-mercurial name)
│   ├── tracked-ids                              # the four HG-SA ids the lookups search for
│   ├── fetch                                    # the agent's only web client: listed origins only
│   ├── fetch-origins                            # the origins fetch and WebFetch may reach
│   ├── scratch                                  # stdin -> .scratch/<name> in the worktree
│   ├── git-read                                 # the agent's only git: read-only subcommands, vetted options
│   ├── git-clones                               # the clones git-read -C may enter
│   ├── alas-cve                                 # kernel-tracker helper; unused here, carried from the template
│   ├── check-shape                              # prose and log size, group order (`make check`)
│   └── table-groups                             # the groups in table order, read by check-shape
├── tests/                                       # tests for the helpers (`make check`)
├── systemd/                                     # user-level service unit
│   └── hg-sa-2026-001-tracker-update.service    # runs scripts/auto-update
├── flake.nix, .envrc                            # Nix dev shell: hugo + go + git + resvg + curl
├── Makefile                                     # `make build`, `make dist`, `make banner`, `make check`, `make check-live`
├── LICENSE                                      # CC BY 4.0
├── README.md                                    # user-facing project README
├── WEBSITE.md                                   # publication plan / decisions log
└── CLAUDE.md                                    # this file
```

## The tracker file (`site/content/_index.md`) — important constraints

- It has Hugo front-matter with these required fields: `title`,
  `description`, `layout: "single"`, `date` (published), `lastmod` (last
  updated). Keep all five; the rendering depends on them.
- The H1 has been stripped — Hugo emits the title from front-matter via
  PaperMod's single-post layout. Don't add an H1 back.
- The TOC is generated by PaperMod's auto-TOC. Don't add a manual TOC.
- The "Last updated" date lives in the `lastmod` front-matter field.
- **The tracker is for its human readers, not for you.** Write every
  section for the operator deciding whether their system is exposed —
  the bug, who can reach it, per-distro status, what to do. Keep out
  anything that only explains how the tracker is *built*: row-inclusion
  policy ("no row", "dead weight", "prose only"), verdict-axis or column
  mechanics ("recorded in prose, not columns", "sticky"), the page's own
  scoring ("flips a verdict", "earns a row its green mark", "does not
  change a row's status"), and tracking methodology. Those live here in
  `CLAUDE.md` (and `~/src/cve-tracker-template/DESIGN.md`) — stating
  them in the tracker too duplicates them and drifts. State the
  reader-relevant *fact* ("7.0.y is EOL and unpatched — permanently
  vulnerable"), never the policy behind it, and what the host needs
  ("the only remedy is a fixed build"), never what the table does. In
  particular, when prose covers a row-less item (a dead series, an
  untracked release), end with the consequence and the way out for a
  host still on it ("no fix is coming — switch to the current default
  kernel"), never with the row decision ("so it gets no row here") — the
  reader can see the table for themselves.
- **Per-distro `###` prose: shape and budget.** Open a section with one
  or two sentences; put anything enumerable (advisories, kernel series,
  streams, flake refs) in a bullet list; give every other idea its own
  short paragraph — none longer than about eight rendered lines. Before
  adding a sentence, check that it says something no table cell says:
  never restate a row's version, date, verdict, or *Status* note.
  Provenance (commit SHAs, "confirmed via …", mirror lag) belongs in the
  verification log. **When a row flips, rewrite the section to describe
  the current state** — never append "now fixed" / "has now" sentences to
  the old text. The section should read as if written fresh today.
- **One command per fenced code block, no inline comments.** Each `bash`
  code fence holds a single command with nothing after it on the line. Put
  any clarifying note in the prose *before* the block.

## Update workflow

1. Edit `site/content/_index.md` (or any file under `site/`).
2. Optional: `cd site && hugo server` for a preview at
   <http://localhost:1313/HG-SA-2026-001/>.
3. `make build` — emits to `site/public/` (gitignored).
4. `make dist` — runs `make build`, then rsyncs `site/public/` to
   `haig:/HG-SA-2026-001/` with `--delete`.

## Social banner

The OpenGraph / social-preview image is **generated**, not hand-edited:

- Source: `site/assets/hg-sa-2026-001-tracker.svg` (a 1200×630 SVG — the
  standard OG size). Edit this.
- Output: `site/static/hg-sa-2026-001-tracker.png`, produced by
  `make banner` (which runs `resvg`). Hugo copies it from `static/`
  into `public/` and PaperMod references it via the `cover:`
  front-matter.

The PNG is committed so `make build` / `make dist` never need a
rasteriser. Run `make banner` only after editing the SVG, then commit
the regenerated PNG.

`make banner` needs `resvg` and the **Roboto** font family installed.
The Nix flake provides `resvg`; on Debian, `apt install
fonts-roboto-unhinted` provides the font. resvg's `Fallback from
Roboto` warnings mean the SVG asked for something the Roboto faces
can't supply — only weights Roboto ships (400/500/700/900, *not* 800),
and only glyphs it covers (plain Latin text; no arrows or other
symbols — draw those as SVG `<path>`/`<polygon>`).

## What flips a verdict — every applicable fix, and only that

A row's verdict is one question: does this Mercurial build carry the
fix for **every advisory that applies to its version**?

| Version | Applies |
|---|---|
| 7.1 to 7.2.5 | all four |
| 2.6 to 7.0.x | HG-SA-2026-001, HG-SA-2026-003, HG-SA-2026-004 |

**The threshold is one release: 7.2.6.** Mercurial fixed the current
series only. The release notes say "No new upstream releases are
planned for older lines"; the project hands backported patches to
distributions on request. So:

- **A pristine-upstream build** (FreeBSD ports, nixpkgs, OpenBSD
  ports, pkgsrc) is fixed at 7.2.6 or later — nothing needs to name
  an advisory. A later series (7.3 and on) will contain the fixes
  from its first release, but confirm that from its release notes
  before calling a build of it fixed.
- **A build of 7.1 or older** (Debian's stable suites, the NixOS
  26.05 names) is fixed only by a backport: a changelog entry or
  patch naming each applicable advisory (the helpers report the ids
  from `scripts/tracked-ids` they find), or on Debian the security
  tracker saying so.
- **7.2.5 is not fixed.** Its change `dcce5189661e` blocks the one
  known attack for HG-SA-2026-002 by accident and leaves the bug; the
  other three are untouched.

A row is Fixed only when every applicable fix is in; a backport of
some but not all leaves it `:x: Vulnerable`, with a Status note
naming what is still missing (`Vulnerable — HG-SA-2026-004
unpatched`). If a source later changes an affected range so that a
row's version falls outside it, drop that advisory from the row's
requirement and say why in the `###` prose.

The Debian security tracker is authoritative for Debian rows. Never
compare a Debian version against 7.2.6.

Exposure — whether a host handles untrusted repositories, serves
archives, uses subrepositories, or updates with parallel workers — is
reader guidance for the Detection and Mitigation sections. It is
**never** a column or a `:warning: Mitigated` verdict.

The combined *Patch status* table is the **single source** for every
row's versions, dates, and status — upstream and distros alike.
Columns: `Distribution | Release | Current version | First fixed |
Fixed since | Status`, with `{.distros}` on the line **immediately
after** the table. Upstream Mercurial is the **first** "distribution",
labelled `Mercurial`, with the one row `7.2 series`; its prose lives
in the `### Mercurial` subsection. Don't restate the table's columns
in prose, and do not add a column per advisory. The version cells
hold versions only — the verdict lives in *Status* as the emoji
**plus a one-word verdict** and an optional short note after an em
dash; longer caveats go in the `###` prose.

### Row order inside the table

Rows sharing a **Distribution** value must be **contiguous**.
`layouts/partials/extend_footer.html` renders each consecutive run as
one group heading row, so a row inserted between two `nixpkgs` rows
renders the label twice and breaks the grouping.

The groups come in the order `scripts/table-groups` lists them, and
so do the `###` sections and the verification log's entries;
`scripts/check-shape` fails `make check` and the scheduled run
otherwise, and when a Distribution cell belongs to no listed group.
A heading or log entry counts as a group's when it starts with the
group's name, so name a log entry for where it sorts. Add a
distribution to that file in the same change as its rows (an
interactive-session job: the headless run cannot edit `scripts/`).

Group order: Mercurial first, then the distributions alphabetically
regardless of case — Debian, FreeBSD ports, NixOS, nixpkgs, OpenBSD
ports, pkgsrc — which `tests/test_table_groups.py` holds
`scripts/table-groups` to. Within a group:

- **Debian:** sid → forky → 13 (trixie) → 12 (bookworm).
- **FreeBSD ports:** `main`, then the quarterly branches
  **descending**.
- **NixOS:** channels paired with their `-small` gate, newest
  first: the unstable pair, the 26.11 pair, the 26.05 pair.
- **nixpkgs:** `master` branch, `release-26.11` branch,
  `release-26.05` branch, then `nixpkgs-26.11` and
  `nixpkgs-unstable`.
- **OpenBSD ports:** `-current`, then 8.0 `-stable`.
- **pkgsrc:** `pkgsrc-current` first, then the quarterly branches
  **descending**.

The nixpkgs group reads as the fix flowing downstream, so *Fixed
since* should come out non-decreasing there — a visible check that no
channel predates the branch it derives from. The NixOS pairs are a
deliberate exception to date order: the `-small` gate usually leads
its sibling by a day or two, so date order would split the pairs.
Don't "fix" that.

## Routine run scope — live Current version, sticky verdict columns

The **Current version** column is **live**: refresh it for **every**
row on every run — upstream point releases and distro package versions
alike — and record any movement. A Current-version bump alone is a
real content change: record it and bump `lastmod`. The **verdict
columns are sticky**: *First fixed*, *Fixed since*, and *Status*
change **only** when a row actually flips (see *What flips a
verdict*). A version bump that does not carry the fix moves the
*Current version* cell and **nothing else**. A partial backport is the
one in-between case: the row stays `:x: Vulnerable`, and its Status
note changes to name the advisories still missing. Staged is the
other: a move between Vulnerable and Staged, either way, changes
*Status* alone, and a Staged row's note follows the staged fix
(where it sits, which version); *First fixed* and *Fixed since* stay
`—`.

**Live versions appear only in the *Patch status* table.** Never
repeat a row's *Current version* value (or any other value the routine
run refreshes) in the `###` prose or the verification log. Prose and
log name series/lines (`the 7.2 series`) and sticky facts (first-fixed
builds, ship/migration dates) only; a log entry records the *source
and method* for a live value (e.g. "*Current version* from
`scripts/debian-versions`"), never the value itself. A sticky fact
that happens to equal today's live value stays — it is recorded for
the event, not refreshed. A routine Current-version bump then edits
table cells (plus `lastmod`) and nothing else.

**Never record NixOS channel git-revisions** (the
`channels.nixos.org/<channel>/git-revision` pins) in the tracker — they
advance on nearly every run.

`xz -dc`, `grep`, `sort`, and `jq` are in the headless allowlist —
use them for the snapshot pulls, `xz -dc` only as a bare stdin filter
(`… | xz -dc | …`). `curl`, `tee` and `git`
are not: every git command goes through
`~/src/HG-SA-2026-001/scripts/git-read [-C <clone>] <subcommand> …`, which
runs the subcommands that only read, with the options it knows for
each, in the worktree or in a clone listed in `scripts/git-clones`
(`git-read -h` names them); every
web request goes
through `~/src/HG-SA-2026-001/scripts/fetch <url>` (`-I` for headers
only), and a scratch file is written with
`… | ~/src/HG-SA-2026-001/scripts/scratch <name>`, which saves
standard input as `.scratch/<name>` in the worktree (a `>` redirection
into the worktree is refused). `awk`, `sed`, `python3`, and `cat` are
not allowlisted either; the recipes below never need them. Pull only
Mercurial versions and advisory state — the tracker records no other
per-distro facts.

`sort` is allowed only as a stdin filter: `sort`, `sort -u` and
`sort -V`. `sort -o` is refused.

`date` is allowed as `date -u +%F` (its `-f` option is refused).
`xq` is not allowlisted (it reads any file named after its query):
XPath queries go through
`~/src/HG-SA-2026-001/scripts/xpath [-n] [-s <name>] <query>`, which runs it on
standard input, or with `-s` on `.scratch/<name>`.

## Conventions for status entries

A *Status* cell is the emoji plus its one-word verdict, optionally
followed by an em dash and a short note. A note must add information
the row's other columns do not: don't restate the verdict (`Vulnerable
— no fix yet` just repeats `Vulnerable`) or the version already shown.
Keep a note only when it adds something — the advisories a partial
backport still lacks, what is staged where, an advisory (`DSA-…`,
`DLA-…`) or pkgsrc pull-up ticket, or the audience of a row (`channel
for non-NixOS Nix users`). A vulnerable row needs no `needs 7.2.6`
note: the threshold is the same for every row.
The verdicts:

- `:white_check_mark: Fixed` — the build carries every applicable fix
  (confirmed, not merely announced): set *First fixed* to the first
  fixed build and set *Fixed since*.
- `:warning: Staged` — the fix is committed but not yet in the
  user-facing channel. For example, a Debian upload accepted into
  unstable that the archive does not carry yet (the security tracker
  already names it as the fixed version), one accepted into
  `*-proposed-updates` and awaiting the point release, the OpenBSD
  `-stable` branch updated while `packages-stable` has no rebuilt
  package, a pkgsrc pull-up requested but not yet committed to the
  quarterly branch, a nixpkgs bump sitting on a staging branch, or
  one on `master` or a `release-XX.YY` branch that a channel has not
  published (see the NixOS recipe). Staged is **not** a fix — *First
  fixed* and *Fixed since* stay `—`, and the Status note names what
  is staged where.
- `:x: Vulnerable` — at least one applicable fix is missing from the
  build.
- `:heavy_minus_sign: Not affected` — none of the four applies to the
  row's version. HG-SA-2026-001 and HG-SA-2026-004 cover every
  release before 7.2.6, so no row this tracker carries can be.
- `:grey_question: Unverified` — not yet verified.

There is no `:warning: Mitigated` for this tracker: the release
notes' workarounds (`storage.revlog.validate-delta-base`,
`worker.enabled = no`, `subrepos.hg:allowed = no`, leaving
`web.allow-archive` off, and so on) are operator choices that leave
the code vulnerable.

### "First fixed" and "Fixed since" columns

Both are **sticky**, set when a row flips to fixed, and stay `—` while
the row is vulnerable, staged, unverified, or not affected. *First
fixed* is the first release or package build carrying every applicable
fix — 7.2.6 for the `Mercurial` row, from the advisory / changelog /
version history for distro rows. For a NixOS or nixpkgs channel row
it is the Mercurial version the channel built at its first fixed
release, never that release's name. *Fixed since* is the date
it first held (see *"Fixed since" is derived, never "today"* below).
Only touch either if the verdict flips again or the recorded
first-fixed build turns out to have been wrong.

**A release born fixed has no *Fixed since* date.** A branch cut, or a
channel or release first published, *after* the fix landed in what it
was made from never shipped a vulnerable build, so no day exists on
which it was fixed — and its birth date in that column reads as a late
fix beside rows that really did flip. Leave *Fixed since* `—`, keep
*First fixed*, and say so in *Status*:
`:white_check_mark: Fixed — since the branch was cut` for a branch,
`:white_check_mark: Fixed — from its first release` for a channel or
release (a row whose *Status* already carries a note, such as a via
row, keeps that note). The birth date goes in the verification log.

### Verification log

The section has a fixed shape: a short reader-facing intro paragraph
stays **visible**, and the log body is collapsed inside a
`{{< details summary="Full verification log" >}} … {{< /details >}}`
shortcode wrapper (rendered by
`site/layouts/shortcodes/details.html`). Keep the intro and the
wrapper intact. Inside the wrapper the
subsections are `####` headings (h4 — below the ToC's `endLevel`, so
the collapsed content has no ToC anchors pointing into it).

Log entries are **one top-level bullet per source or topic**, opening
with a terse bold lead and the method attribution (e.g. `**Debian**
(via …):`), followed by **one fact per nested sub-bullet** — never run
multiple facts together into a paragraph-bullet. Sub-bullets follow
the table's ordering conventions.

**Budget and growth.** A lead names the topic and the source or method
and stops there — at most four lines, no facts. A sub-bullet holds one
fact in at most six lines; if it needs more, it is two facts. When a
run learns something new, add or edit a sub-bullet — never extend the
lead or append a clause to a neighbouring sub-bullet. Name each pairing
explicitly (`6daa7f0` on `master`, `38fa3e0` on `bookworm-6.8`) rather
than relying on the order of an `A / B` list. `scripts/check-shape`
(run by `make check`) enforces these limits and the eight-line limit on
per-distro paragraphs and bullets. The headless agent runs it on
every run, before it finishes, and fixes what it lists. The
auto-update wrapper runs it again afterwards as the backstop, on
every run in which the worktree's page differs from `origin/main`,
and fails the unit while the page does not pass.

Update the section rather than appending a line per re-check. Edit the
relevant subsection in place — usually the one sub-bullet whose fact
changed. The log carries no dates of its own — the front-matter
`lastmod` is the document's only recency marker, so do not write
verification dates inline.

The log records **facts**, not run outcomes. Never write "no change",
"unchanged from prior run", "no verdict changes this run", or similar prose
anywhere in the tracker — an entry that is still accurate reports that by
staying untouched. This applies just as much on a run that *does* change
something real: update only the lines whose facts changed and leave every
other line exactly as it was.

### Date handling — first-seen / last-changed, not "today"

Dates in the prose are **first-seen / last-changed**, not "today". Only move
a date when the fact it qualifies changes. If the entire run is a no-op,
leave the file alone — nothing is then committed — and don't bump
`lastmod`.

## "Fixed since" is derived, never "today"

A row's *Fixed since* is the date the fix **actually became available**
in that release, derived from the source that shipped it. It is not the
date the agent noticed, and not the date of the run. Every ecosystem
tracked here has a way to derive it:

| Ecosystem | Derive from |
|---|---|
| Mercurial | the first file's `upload_time` for the release in PyPI's JSON API — 2026-12-03 for 7.2.6, which the release notes' heading confirms |
| Debian | sid: the fixed version's `first_seen` in <https://snapshot.debian.org/> (not the changelog's date, which can be a day earlier than the archive carried it); forky: the testing-migration date (see the Debian recipe); stable: the security upload's `first_seen` in snapshot's `debian-security` archive, or the point-release date |
| FreeBSD ports | the commit date of the version bump or patch on that branch (the merge from head on a quarterly branch) |
| NixOS / nixpkgs | `scripts/nixos-first-shipped` for channels; the date the fix landed on the branch (its first-parent merge) for the `master` / `release-*` branch rows |
| OpenBSD ports | `-current`: the commit date on `origin/master`; 8.0 `-stable`: the rebuilt package's date in the `packages-stable` index |
| pkgsrc | the commit date of the version bump or backport patch on that branch |

For a row fixed by a partial backport followed by a later one, the
date is the one on which the **last** applicable fix arrived.

Once set, the date is **sticky**: it moves only if the verdict flips
again or the fixed version changes. Use `—` while a row is vulnerable,
staged, or unverified.

If a date genuinely cannot be derived, record the first-observation
date and say so in the verification log — don't pass it off as a ship
date.

## Upstream Mercurial — PyPI and the project's site

There is no local Mercurial clone (the project's repository is
Mercurial, on `foss.heptapod.net`); the `Mercurial` row is read from
the web. *Current version* of the `7.2 series` row is the newest 7.2
release on PyPI:

```
~/src/HG-SA-2026-001/scripts/fetch https://pypi.org/pypi/mercurial/json | jq -r '[.releases | keys[] | select(test("^7\\.2(\\.[0-9]+)?$"))] | sort_by(split(".") | map(tonumber)) | last'
```

The row was fixed at seed: *First fixed* `7.2.6`, *Fixed since*
2026-12-03. Only *Current version* moves after that. (PyPI's release
list for the 7.2 series starts at 7.2.5; that is how it was at seed,
not a parsing fault.)

The security page lists every advisory with its CVE id or a dash, a
summary, and its fixed version (affected ranges are in the release
notes only), and renders without JavaScript:

```
WebFetch https://www.mercurial-scm.org/security.html
```

Read the release notes section for a newer release when the security
page changes: a changed affected range or fixed version for a tracked
advisory is a tracker change; a newer release that leaves the four
alone only moves *Current version*.

A new series (7.3) gets no row: the table covers the series that
received the security release. Mention it in the commit message.

**The follow-up release is out of scope.** The announcement says
`web.archivesubrepos` should stay off "until a future security
release, of much narrower reach and lesser impact than this one". When
that release and its advisory (HG-SA-2026-006 or later) appear, do
not widen this tracker: say so in the commit message, and the user
decides. The one reader fact it changes is the `web.archivesubrepos`
bullet in `### Mercurial`.

### If CVE ids are assigned

The four had no CVE ids at seed; the security page's CVE column shows
a dash for each. When one appears there (or on the Debian security
tracker, whose temporary entries then turn into CVE pages):

1. Add it to the Summary's *Advisories* row and as a `CVE` column in
   the Advisories table, with a link to its record
   (`https://www.cve.org/CVERecord?id=<CVE>`), and note in the
   verification log where it was first seen.
2. Read the record through the CVE Services API
   (`https://cveawg.mitre.org/api/cve/<CVE>`, plain JSON) for a CVSS
   score and CWE; add a *Severity* figure only with its source named.
3. Name the id in the commit message. Adding it to
   `scripts/tracked-ids` is an interactive-session job (the headless
   run cannot edit `scripts/`), and so is adding NVD, EPSS or KEV
   lookups and their origins to `scripts/fetch-origins`.

The slug and the title stay as they are
(`~/src/cve-tracker-template/LIFECYCLE.md` § "Nickname / CVE — the
slug decision"). kimmo.cloud's archive page sorts its entries by
the advisory id leading each title, prefix first, so this tracker's
entry follows every CVE entry there under its present title.

## Distros tracked

Intentionally narrow. The user runs Debian, NetBSD/pkgsrc, NixOS,
FreeBSD, and OpenBSD; other distros are out of scope to keep the
tracker small and self-validating.

| Row | Source of truth |
|---|---|
| Mercurial `7.2 series` | PyPI's JSON API and the project's security page (above) |
| Debian sid / forky / 13 (trixie) / 12 (bookworm) | Debian security tracker (the `mercurial` source-package page); versions from `scripts/debian-versions` |
| FreeBSD ports `main` / `2026Q4` | local ports clone — `origin/main`, `origin/2026Q4` |
| NixOS `nixos-unstable`, `nixos-26.11`, `nixos-26.05`, and their `-small` channels | local nixpkgs clone at the channel's revision |
| nixpkgs `master` / `release-26.11` / `release-26.05` branches, `nixpkgs-26.11`, `nixpkgs-unstable` | local nixpkgs clone |
| OpenBSD ports `-current` | local ports clone — `origin/master` |
| OpenBSD ports 8.0 `-stable` | the `packages-stable` index; the `OPENBSD_8_0` branch through the CVS web |
| `pkgsrc-current` / `pkgsrc-2026Q4` / `pkgsrc-2026Q3` `devel/py-mercurial` | local pkgsrc clone — `origin/trunk`, `origin/pkgsrc-2026Q4`, `origin/pkgsrc-2026Q3` |

Other distributions (Ubuntu, Fedora, Rocky/RHEL, EPEL, Alpine, Arch,
Amazon Linux, Proxmox VE) are out of scope and should not be added —
the user chose the five above at seed. Rocky Linux 9 has no
`mercurial` of its own (it comes from EPEL), and the zstd tracker
records Rocky 8's module streams as no longer receiving updates. So
are **TortoiseHg, the Windows and macOS installers, and hosting
services** such as Heptapod: nothing on the page names them.
`nixos-25.11` is superseded and is not tracked.

**The Mercurial 7.1 and older series get no upstream row.** They
receive no release, so a row would be a permanent `:x:` with nothing
to refresh; the `### Mercurial` prose says what a host on one must
do.

**Debian bullseye is not mentioned anywhere** — not in the table, not
in the prose, not in the log. Its LTS support ended 2026-08-31, before
the disclosure. Don't add it.

**`pkgsrc-2026Q2` and FreeBSD ports `2026Q3` get no row.** Each
stopped receiving updates when its successor was cut, before the
disclosure, so it can never carry the fix. A release, channel, or
package stream whose updates had already ended before the disclosure
gets no row; one that goes end-of-life *while tracked* keeps its
rows, frozen at their final verdict.

**`pkgsrc-2026Q4` was cut on 2026-12-26**, after 7.2.6 reached trunk,
so its row is born fixed (see *"First fixed" and "Fixed since"
columns*). `pkgsrc-2026Q3` was superseded that day, its row
already fixed: the row stays, and the helper still reads the branch.

**When `pkgsrc-2027Q1` or FreeBSD ports `2027Q1` is cut** (pkgsrc's
around the end of March, FreeBSD ports' at the start of January), the
helper reads the new branch without its being listed and the routine run
adds its rows: see *A new quarterly branch* in the pkgsrc recipe. An
interactive session then adds the branch to `BRANCHES` in the matching
helper and names it here and in the prompt (the headless agent cannot
edit `scripts/`). The older quarterly's rows stay, whatever their
verdict: a row the tracker has carried is not removed when its branch is
superseded. Likewise the OpenBSD `-stable` row moves to 8.1 when that is
released (spring 2027).

## The lookup helpers and `scripts/tracked-ids`

Five helpers read the distro state; each prints one tab-separated
line per row, never fetches a clone, fails loudly rather than
guessing (a missing branch or file, a page that no longer parses, a
failed fetch), and warns when a local clone looks stale. `-h`
documents each one's columns in full.

| Helper | Reads | Prints per row |
|---|---|---|
| `scripts/debian-versions` | the security tracker's source-package pages, the package changelogs | suite, source, version, upstream part, tracked ids the changelog names |
| `scripts/freebsd-ports-versions` | the FreeBSD ports clone on each tracked branch | branch, port, `pkg info` version, tracked ids the port directory names |
| `scripts/nixpkgs-versions` | the nixpkgs clone at each channel's revision | channel, one version per tracked expression, tracked ids the package directory names |
| `scripts/openbsd-ports-versions` | the OpenBSD ports clone on `origin/master` | branch, port, version, tracked ids `patches/` names |
| `scripts/pkgsrc-versions` | the pkgsrc clone on each tracked branch | branch, package, `pkg_info -e` identifier (`?` for `py-mercurial`), tracked ids `patches/` names |

The ids they search for live in `scripts/tracked-ids`, one per line:
the four `HG-SA-2026-…` ids, plus any CVE id assigned later.
Matching is whole-word, so a tracked id never matches inside a longer
one. An id in a helper's last column is a lead, not a verdict: read
the changelog or patch it came from. Debian's trixie update shows
why: its changelog names three of the four, and that is complete,
because HG-SA-2026-002 does not apply to 7.0.

Invoke them by their absolute primary-checkout path
(`~/src/HG-SA-2026-001/scripts/…`), for the same reason as
`nixos-first-shipped` below.


## Dating a NixOS channel flip — `scripts/nixos-first-shipped`

A channel's git-revision pointer only says where the channel is *now*,
so it cannot date a flip that happened before this run.
`nixos-first-shipped` lists the channel's published releases from the
`nix-releases` bucket, binary-searches them for the earliest whose
revision is a descendant of the fixing commit (containment is monotonic
along the release order), and reports that release's publication date.

Find the nixpkgs commit that shipped the fix, then date each channel.
**Pick it by subject, not by recency** — `log -1` on the package
directory returns the newest touch, which is only the fix until the
next point release or an unrelated cleanup. The wanted commit is the
bump to the first fixed version, or the one adding the CVE patch:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/nixos/nixpkgs log --format='%H %cd %s' --date=short origin/master -- pkgs/by-name/me/mercurial
```

```sh
~/src/HG-SA-2026-001/scripts/nixos-first-shipped nixos-unstable <commit>
```

Output is tab-separated: channel, release name, date. Channel names map
to the bucket as `nixos-<x>` → `nixos/<x>/`, `nixpkgs-unstable` →
`nixpkgs/` and `nixpkgs-<x>` → `nixpkgs/<x>/`.

**Invoke it by that absolute primary-checkout path, never as
`./scripts/…`.** A routine run executes inside the auto-update worktree,
where `scripts/` is the `auto-update` branch's copy; the
wrapper's guard compares it against `origin/main` only at start-up,
and the allowlist names only the primary checkout's copy, the reviewed one. This is
the same reason `ExecStart` points at the primary checkout's wrapper. The
worktree copy exists so the file is under version control — not to be
run. The wrapper allowlists each helper by the primary checkout's
absolute path and, when `~/src/<slug>` is the primary checkout (as
under the sweep), by its `~/src/<slug>/scripts/…` spelling, and it
renders the prompt's `@HELPERS@/<helper>` recipes to that absolute
path. A `./scripts/…` call is refused.

Two things to watch:

- Release-branch channels ship the **backport** commit from
  `origin/release-<version>`, not the `master` commit. Look the SHA up
  on the release branch and pass that one, or the search will never
  find a containing release.
- The clone must already contain both the commit and the release
  revisions. It is fetched before each run unless it was within
  the last two hours; the script fails loudly rather than guessing if
  a revision is missing.

Record the **release name** it prints in the verification log — not
in *First fixed*, which holds the Mercurial version built at that
release (the name ends in its revision; read the expression there with
`~/src/HG-SA-2026-001/scripts/git-read -C ~/src/nixos/nixpkgs show <rev>:pkgs/by-name/me/mercurial/package.nix`).
Never record channel git-revisions in the tracker — they advance on
nearly every run.

## NixOS channel verification recipe

The agent reads package versions from a local nixpkgs clone at
`~/src/nixos/nixpkgs`. Each channel has a git-revision pointer at
`https://channels.nixos.org/<channel>/git-revision` (302 →
`releases.nixos.org`; `scripts/fetch` follows it, both origins being
listed in `scripts/fetch-origins`). The clone
is fetched before every run unless it was fetched within
the last two hours, so a fast-moving channel can still be ahead of it;
for interactive use refresh it yourself with
`git -C ~/src/nixos/nixpkgs fetch --quiet origin` first.

Track the two rolling channels, the four current-release channels (26.11
and 26.05), and the two channels for non-NixOS users: `nixpkgs-unstable`
and `nixpkgs-26.11`. Each release has one such channel: it was named
`nixpkgs-XX.YY-darwin` up to 26.05 and is plain `nixpkgs-XX.YY` from
26.11 on, so neither `nixpkgs-26.05` nor `nixpkgs-26.11-darwin` exists.
`nixpkgs-26.05-darwin` is not tracked. The `-small` variants have a
lighter Hydra gate and usually lead their siblings by hours to days.
Which release channels are tracked changes only in an interactive
session.

**A release's rows are never retired.** A release that ships while
the tracker runs adds its rows, and the one it supersedes keeps
every row the tracker already has — channels, branch and
`nixpkgs-XX.YY` alike, fixed or not — frozen at their final verdict
once its channels stop updating. Removing a row needs the user's
agreement in an interactive session.

```sh
~/src/HG-SA-2026-001/scripts/nixpkgs-versions
```

It prints each channel's version, as pinned by
`pkgs/by-name/me/mercurial/package.nix`, and the tracked ids named
anywhere in `pkgs/by-name/me/mercurial`. The path is the same on
every tracked channel and branch. nixpkgs builds the pristine upstream
release, so 7.2.6 or later is fixed even when the last column is `-`.
The other direction: a release branch may carry the fixes as patches
on an older version rather than as a bump — the 26.05 names are on
the 7.1 series, which upstream does not release for, so a backport
there is patches or a move to 7.2.6. Read the expression, not just
the version string, and confirm every applicable advisory is covered
before calling a patched row Fixed.

**Several attributes in one file.** Where nixpkgs defines every
series of the package in a single file, one attribute each
(`openssl_3_5 = common { version = "…"; … };` in
`openssl/default.nix`), the helper's `EXPRS` lists
`<file>:<attribute>` expressions and the column is the version
inside that attribute's definition. **`none` in a column means the
channel's file does not define that attribute**: the channel has no
such package and no such row — a release branch keeps attributes the
development branch has dropped. A file defining none of its tracked
attributes is an error, not a row of `none`s: the definitions have
moved, and the expression list needs an interactive session. A
`none` where the table has a row, or a version where it has none, is
not fixed by adding or removing rows: report it in the commit
message. The ids column still covers the whole directory, so it
cannot say which attribute a patch belongs to — read the expression
for that attribute before calling a patched row Fixed.

**A row is Staged whenever the fix is upstream of it** (the user
decided this on 2026-12-06). A fix reaches a row along one of two
chains:

- `staging` → `staging-next` → `master` → `nixos-unstable-small`,
  `nixos-unstable`, `nixpkgs-unstable`
- `staging-XX.YY` → `staging-next-XX.YY` → `release-XX.YY` →
  `nixos-XX.YY-small`, `nixos-XX.YY`, `nixpkgs-XX.YY` (26.11 only)

For each row:

- **Fixed** — the row's own revision builds Mercurial with every
  applicable fix.
- **Staged** — it does not, but a branch earlier in its chain does.
  The note names the branch **nearest the row** that carries the fix
  and the version that branch builds: ``:warning: Staged — 7.2.6 on
  `staging` `` for the `master` row or a channel of `master`, ``… on
  `staging-next` `` once it is there, ``:warning: Staged — 7.2.6 on
  `master` `` for a channel that has not published a fix `master`
  has.
- **Vulnerable** — the fix is nowhere in the row's chain. The chains
  do not cross: a fix on `master` or `staging` does not stage a
  `release-XX.YY` row or its channels, whose backport is not
  committed yet.

The channels of one chain are not upstream of each other: a fix that
`nixos-unstable-small` has published and `nixos-unstable` has not is
`on master` for the latter.

A branch carries the fix by the same test as a row: 7.2.6 or later,
or patches read and confirmed to cover every applicable advisory —
the note is then ``Staged — patches on `staging-26.05` ``, naming no
version. If no upstream branch carries it any more (a revert), the
row goes back to `:x: Vulnerable`.

Read the staging branches with the same helper:

```sh
~/src/HG-SA-2026-001/scripts/nixpkgs-versions branch:staging-next branch:staging branch:staging-next-26.11 branch:staging-26.11 branch:staging-next-26.05 branch:staging-26.05
```

Rewrite the note when the staged fix moves along the chain, or when
the staged version changes; *First fixed* and *Fixed since* stay `—`
until the row's own revision has the fix. A row that already has
another note keeps it after a semicolon (``Staged — 7.2.6 on
`staging`; channel for non-NixOS Nix users``). If the staging read
fails, leave alone what depends on it — a move between Vulnerable
and Staged for a branch row, and any `on staging*` note; flips to
Fixed and `on master` / `on release-XX.YY` notes follow the other
reads.

The verification log records the commit that brought the fix to each
staging branch and the date it landed there — the branch's
first-parent entry, picked by subject. Both are sticky facts. If no
entry has the bump's subject, a merge made with its parents swapped is
hiding it: follow that merge's second parent. Where the fix sits now
is the Status note's to say, not the log's:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/nixos/nixpkgs log --first-parent --format='%h %cd %s' --date=short origin/staging -- pkgs/by-name/me/mercurial/
```

A channel that has moved past the clone's last fetch prints an
`unresolved` row and the script exits 3 after the other channels:
record nothing for that channel this run — the other rows are still
good — and never read it as the package leaving the channel. Exit 1
is a failure, possibly after some rows: record nothing from it.

**Cover flake users too.** A flake input like
`github:NixOS/nixpkgs/nixos-unstable` resolves to the git *branch* of
that name, which the channel bot advances to the published revision —
so an input following a channel name is answered by that channel's row.
The ungated branches are not: `master` and `release-XX.YY` carry the fix
from the moment it lands on them, usually a day or three before the
channel publishes it — the window in which the channel's row reads
Staged. Track them as their own rows, reading them with
`branch:master` / `branch:release-XX.YY`:

```sh
~/src/HG-SA-2026-001/scripts/nixpkgs-versions branch:master branch:release-26.11 branch:release-26.05
```

Order those rows by propagation — `master`, then the release branches,
then the channels that republish them (see the row-order rule in
`~/src/cve-tracker-template/DESIGN.md`). *Fixed since* then comes out
non-decreasing down the group, which is a visible check that no channel
predates its branch.

A branch row's *Fixed since* is the date the fix landed on that branch
(the rule and its rationale are in
`~/src/cve-tracker-template/DESIGN.md`).
`nixos-first-shipped` does not apply, since nothing publishes an
ungated branch. The branch's first-parent history gives the date; its
entry for the fix is the merge that brought it in, or the commit
itself if it was pushed directly:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/nixos/nixpkgs log --first-parent --format='%h %cd %s' --date=short origin/<branch> -- pkgs/by-name/me/mercurial
```

The branch dates also bound the channel dates: no channel can be fixed
before the fix landed on the branch it derives from, which is a free
cross-check that the channel dates were derived rather than stamped.

Once a row reads **fixed**, its verdict columns stay put for any later
same-verdict change — including a routine upstream point release
already past the fix: don't touch *First fixed*, don't re-anchor *Fixed
since*. Its *Current version* still moves, per *Routine run scope*
above.

If `~/src/nixos/nixpkgs` is missing, fail loudly rather than guessing.

## pkgsrc verification recipe

pkgsrc (the NetBSD package collection; also used on SmartOS, macOS via
pkgin, etc.) lives in a local clone at `~/src/netbsd/pkgsrc`. Track
`origin/trunk` (= `pkgsrc-current`, the rolling tip), the current
quarterly stable branch, `origin/pkgsrc-2026Q4`, and its predecessor
`origin/pkgsrc-2026Q3`, superseded while tracked — quarterly
branches receive fixes by cherry-pick and can lag trunk by weeks, and
quarterly is what most pkgsrc hosts actually run.

Mercurial is built by `devel/py-mercurial`; `devel/mercurial` is a
meta-package that depends on it. The version is `VERSION` in
`devel/py-mercurial/version.mk`, which the meta-package reads too.

```sh
~/src/HG-SA-2026-001/scripts/pkgsrc-versions
```

**It prints `?` for this package, by design**: the name starts with
the Python version (`PKGNAME=${PYPKGPREFIX}-${DISTNAME}`), which the
helper will not guess. Its last column — the tracked ids named in
`devel/py-mercurial/patches/`, in file names or patch bodies — is
still good. Build the identifier `pkg_info -e` reports by hand,
`py<NNN>-mercurial-<VERSION>` plus `nb<PKGREVISION>` when the
Makefile sets one, from three files on each branch:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc show <branch>:devel/py-mercurial/version.mk
```

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc show <branch>:devel/py-mercurial/Makefile
```

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc show <branch>:lang/python/pyversion.mk
```

`<NNN>` is `PYTHON_VERSION_DEFAULT` in the last — **314 on trunk and
`pkgsrc-2026Q4`, 313 on `pkgsrc-2026Q3`** when 2026Q4 was cut. Never
record `?` as a version.

`PKGREVISION` bumps for many reasons besides security patches —
recursive bumps for shared-library ABI, dependency tweaks,
build-system tweaks (trunk's `nb1` at seed is the switch to the
packaged `py-zstandard`) — so on its own it implies nothing about the
tracked advisories. `VERSION` at 7.2.6 or later is the whole verdict;
below that, only a patch naming each applicable advisory fixes the
package.

Derive a flip's *Fixed since* from the package's history on the
branch that flipped, picking the fixing commit by **content**, not by
subject or recency — quarterly commits are titled `Pullup ticket
#NNNN …`, and a later unrelated touch makes `log -1` wrong. For a
version bump, search `version.mk`:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc log --format='%h %ad %s' --date=short -G '^VERSION=' <branch> -- devel/py-mercurial/version.mk
```

It lists every commit that changed `VERSION`, newest first; the
fixing one is the oldest whose version is 7.2.6 or later. For a
backport patch, which leaves `VERSION` alone, search the patches for
each advisory instead:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc log --format='%h %ad %s' --date=short -G 'HG-SA-2026-<nnn>' <branch> -- devel/py-mercurial/patches/
```

Record the full identifier, `nbN` included, in the row — that is what
`pkg_info -e` prints on a host.

If `~/src/netbsd/pkgsrc` is missing, fail loudly rather than guessing.

### A new quarterly branch

NetBSD cuts a quarterly branch every three months, at the end of
March, June, September and December. `scripts/pkgsrc-versions` reads
any quarterly branch in the clone that is newer than every one in its
list: it prints that branch's rows after the listed ones and names
the branch in a warning. **The routine run that first sees such rows
adds them to the tracker** — the same set of rows the older quarterly
has, in the same cell wording, directly above the older quarterly's
rows — with verdicts from the usual rule applied to what the new
branch builds.

**Expect a fixed row to be born fixed.** A quarterly branch is cut
from trunk and inherits its fixes, so a fix that was on trunk before
the cut has no commit of its own on the branch. The branch's own
history lists only what landed after the cut, oldest first:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/netbsd/pkgsrc log --first-parent --reverse --format='%h %cd %s' --date=short origin/trunk..origin/<branch>
```

Find the fixing commit on the new branch by content, as above. If it
is not in that list, the branch inherited it. Then:

- ***Fixed since*: none.** Leave the cell `—` and give the reason in
  *Status*: `Fixed — since the branch was cut`. A via row keeps its
  `via` note.
- ***First fixed*:** the identifier the branch built at the first
  commit the command above prints;
  `~/src/HG-SA-2026-001/scripts/pkgsrc-versions -b <commit>` reads it.
- **Log the birth date instead:** the date on the first line the
  command above prints, the earliest day the branch can be shown to
  exist. If it prints nothing yet, record the date of the run and say
  so.

A row that is not fixed on the new branch gets the verdict and note
the usual rule gives it, and a fix that reaches the branch later, by
pull-up, is dated and versioned by the usual rules.

**The superseded quarterly's rows stay**, fixed ones included, and
the helper goes on reading that branch. pkgsrc maintains only its latest quarterly
branch, so rewrite the `### pkgsrc` prose for the new state: the new
branch is the current quarterly, and for a row still vulnerable on
the old one no fix is coming — a host on it moves to the new
quarterly or to `pkgsrc-current`. Add one sub-bullet for the cut to
the verification log's pkgsrc entry.

**Say in the commit message that the branch was cut and its rows
added.** That is how the cut gets noticed, and an interactive session
then finishes the job, which the headless run cannot (it edits no
`scripts/`): list the branch in the helper's `BRANCHES`, and name it
in `CLAUDE.md`'s tables and recipes and in the prompt. Nothing is
retired: the superseded quarterly keeps its rows whatever their
verdict, and stays in `BRANCHES`.

A package the new branch does not carry prints `absent` there and
gets no row. If the helper fails on the new branch, record nothing
for pkgsrc that run and say why in the commit message.

If `~/src/netbsd/pkgsrc` is missing, fail loudly rather than guessing.

**FreeBSD ports quarterly branches** — cut at the start of January,
April, July and October — are handled the same way:
`scripts/freebsd-ports-versions` reads a new one without its being
listed, prints its rows after the listed ones and names it in a warning,
and the routine run that first sees those rows adds them and reports the
cut in its commit message. There `origin/main..origin/<branch>` lists
the branch's own commits and
`~/src/HG-SA-2026-001/scripts/freebsd-ports-versions -b <commit>` reads
the version at the first of them. A port the new branch does not carry
prints `absent` there and gets no row.

### The clone is the source; a commit mail is a one-off exception

The git clone is the only pkgsrc source to check. Don't poll
`mail-index.netbsd.org`, don't read the CVS tree, and don't go looking
for a newer source when the clone reports a row as vulnerable — a
package that hasn't been updated yet is the normal answer.

If the git conversion is down (it has happened, for hardware reasons),
a commit mail **the user hands over** may confirm an update the clone
cannot show yet; cite it in the tracker. Once a fact is recorded that
way it outranks a lagging clone: if a row is ahead of what the clone
shows, believe the tracker and leave the row alone. Only revise such
a row downwards once the clone has advanced past the recorded date
and still disagrees — that would be a real reversal (a backed-out
commit), not a stale mirror. The same rule holds for the FreeBSD and
OpenBSD ports clones.

## FreeBSD ports verification recipe — `scripts/freebsd-ports-versions`

The ports tree is cloned at `~/src/freebsd/ports`; track
`origin/main` and the current quarterly branch `origin/2026Q4` —
quarterly gets security fixes by merge and is what the `quarterly`
package set builds from. FreeBSD's base system has no Mercurial.

```sh
~/src/HG-SA-2026-001/scripts/freebsd-ports-versions
```

It reads `devel/mercurial` on both branches and prints the version
`pkg info` shows — PORTVERSION (or DISTVERSION) with `_N` for a
PORTREVISION and `,N` for a PORTEPOCH — and the tracked ids any file
in the port directory names. A `?` means the helper could not work
the version out safely: read the Makefile with
`~/src/HG-SA-2026-001/scripts/git-read -C ~/src/freebsd/ports show <branch>:devel/mercurial/Makefile`, never
record `?`.

**A PORTREVISION bump is not a fix.** The port went to 7.2.4_1 on
2026-11-24 in `a9844c5f4e09`, a tree-wide CPE metadata change. The
fix is 7.2.6 or later, or a patch under `devel/mercurial/files/`
naming each applicable advisory.

*Fixed since* is the commit date of the bump or patch on that branch,
found by content; on the quarterly branch the commit is the MFH (merge
from head), which carries its own date:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/freebsd/ports log --format='%h %cd %s' --date=short -G '^(PORT|DIST)VERSION=' origin/2026Q4 -- devel/mercurial/Makefile
```

Binary packages lag the tree by days; the rows record the tree.
Don't add rows for the package sets.

VuXML is FreeBSD's advisory source, and `pkg audit` reads it. Count
the entries naming a tracked advisory:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/freebsd/ports show origin/main:security/vuxml/vuln/2026.xml | grep -c -E 'HG-SA-2026-00[1-4]'
```

At seed it had none, so `pkg audit` passes a vulnerable `mercurial` —
a reader fact the `### FreeBSD ports` prose states. When an entry
appears, read its version range (the `<range>` under the `mercurial`
package name) and rewrite that sentence to say what `pkg audit` now
flags. A VuXML entry never flips a row: only the port's version does.

If `~/src/freebsd/ports` is missing, fail loudly rather than guessing.

## OpenBSD verification recipe — `scripts/openbsd-ports-versions`

OpenBSD's base system has no Mercurial, so the rows are ports. The
ports tree is cloned at `~/src/openbsd/ports`; its GitHub mirror
carries **only `master`** (`-current`), so the `-stable` row is read
from the package mirror and the CVS web instead.

```sh
~/src/HG-SA-2026-001/scripts/openbsd-ports-versions
```

It reads `devel/mercurial` on `origin/master` and prints the version
part of the package name — with `pN` for a REVISION and `vN` for an
EPOCH — plus the tracked ids `patches/` names. The port is a
multi-package (`-main`, `-x11`), and the version is the `-main`
subpackage's, `REVISION-main` included (`7.2.4p0` for
`REVISION-main = 0`; at seed, on 7.2.6, the Makefile sets none):
record it as printed. A `?` means the helper could not work the
version out safely: read the Makefile, never record `?`:

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/openbsd/ports show origin/master:devel/mercurial/Makefile
```

*Fixed since* for the `-current` row is the commit date on
`origin/master`, found by content (7.2.6 arrived in `8043ff7ff6e`,
2026-12-03):

```sh
~/src/HG-SA-2026-001/scripts/git-read -C ~/src/openbsd/ports log --format='%h %cd %s' --date=short -G '^MODPY_DISTV' origin/master -- devel/mercurial/Makefile
```

The 8.0 `-stable` row has two sources. The `packages-stable` index
shows what a host can install; a rebuilt package appears there with
its build date:

```sh
~/src/HG-SA-2026-001/scripts/fetch https://cdn.openbsd.org/pub/OpenBSD/8.0/packages-stable/amd64/ | grep -A1 -E 'href="mercurial-[0-9][^"]*"'
```

The file name carries the version (`mercurial-7.2.6.tgz`); the date
on the line after it is a flip's *Fixed since*. A package absent from
`packages-stable` is the release version, read from
`8.0/packages/amd64/` the same way — `mercurial-7.2.4.tgz` at seed.
Don't record the index's file sizes, the `mercurial-x11` package, or
the `debug-` packages.

The port on the `OPENBSD_8_0` branch shows what the next rebuild
carries; the CVS web serves any file at a branch tag, and the
Makefile's log names the commit:

```
~/src/HG-SA-2026-001/scripts/fetch 'https://cvsweb.openbsd.org/checkout/ports/devel/mercurial/Makefile?rev=OPENBSD_8_0' | grep -E 'MODPY_DISTV|REVISION'
```

```
~/src/HG-SA-2026-001/scripts/fetch https://cvsweb.openbsd.org/log/ports/devel/mercurial/Makefile | grep -A8 'Tags: 8\.0 '
```

At seed the branch was already at 7.2.6 (revision 1.142.2.1,
2026-12-03, "update to mercurial-7.2.6") with no rebuilt package
yet. The three states:

- **Fixed** — `packages-stable` has `mercurial` at 7.2.6 or later:
  that package is *First fixed*, its index date *Fixed since*.
- **Staged** — the branch is at 7.2.6 or later and the index has no
  such package yet (`Staged — 7.2.6 committed, package not rebuilt
  yet`).
- **Vulnerable** — neither.

**A rebuilt package of an older version is a lead, not a verdict.**
If `-stable` ever carries the fix as patches on an older version
instead, the version cannot flip the row: read the branch's patches
from the CVS web (a file added on the branch only lives under
`patches/Attic/`; one that also exists on `master` is under
`patches/`) and flip only when they cover every applicable advisory.

If `~/src/openbsd/ports` is missing, fail loudly rather than guessing.

## Debian verification recipe

One command reads every tracked suite's version and what its
changelog says:

```sh
~/src/HG-SA-2026-001/scripts/debian-versions
```

It records a **single** version per suite: the `<suite>-security`
one where the security archive is ahead (DSA / DLA uploads land
there first), otherwise the plain suite's — a point release can put
the main archive ahead, and the helper compares the two with the
host's `dpkg` rather than always preferring the security row. A
tracked id in its last column means the changelog names it.

The verdict comes from the security tracker. The advisories have no
CVE ids, so there is no page per CVE: the tracker follows each one as
a temporary entry (`TEMP-0000000-…`) whose *Description* is the HG-SA
id. All four are listed, with each suite's status, on the source
package's page, which renders without JavaScript and WebFetch can
read directly:

```
WebFetch https://security-tracker.debian.org/tracker/source-package/mercurial
```

Each entry links to its own page
(`https://security-tracker.debian.org/tracker/TEMP-…`), which names
the fixed version per suite. **Find the entries by their HG-SA
description, never by a recorded TEMP name**: the tracker calls the
names "automatically generated" and "not for external reference",
and an entry gets its CVE id as its name once one is assigned (see
*If CVE ids are assigned*). For the same reason no TEMP name goes on
the page or in the log.

**The tracker's own verdict is authoritative.** Never compare a Debian
version against 7.2.6: Debian backports the patches onto 6.3
(bookworm) and 7.0 (trixie), so a version compare reads every fixed
suite as vulnerable. This is the single most common way a package
tracker goes wrong.

A suite is **Fixed** only when every entry says fixed or not-affected
for it (see *What flips a verdict*). The tracker lists
HG-SA-2026-002 against bookworm and trixie too, although 6.3 and 7.0
predate that bug; follow the tracker — a row flips when it says so
for all four. A DSA that closes some of them leaves the row `:x:
Vulnerable` with a note naming the advisories still open, and the DSA
id and what it closed go in the `### Debian` prose and the log. An
advisory with no entry on the page at all is not fixed.

**A fix the archive or the tracker has not caught up with is
Staged.** Two cases, neither of which makes a row Fixed:

- An entry names a fixed version for a suite that the archive does
  not carry yet — sid at seed, with 7.2.6-1 accepted into unstable
  and the tracker's version column still at 7.2.5-1: `:warning:
  Staged — 7.2.6-1 uploaded, not in the archive yet`.
- `scripts/debian-versions` shows a suite at upstream 7.2.6 or later,
  or with every applicable id in its last column, while an entry
  still lists the suite as vulnerable: `:warning: Staged — in the
  archive, security tracker pending`.

*First fixed* and *Fixed since* stay `—`. The row flips on the run
that finds the tracker and the archive agreeing, dated by the usual
rule, and goes back to Vulnerable if the fixed-looking version leaves
the archive first.

Once a suite reads **fixed**, its *First fixed* cell is sticky: a
packaging rebuild after the fix (a `-N` increment, or a `+debNuM` bump)
moves *Current version* only, per *Routine run scope* above. Keep
*First fixed* at the version the tracker named as fixed, and don't
annotate the prose with "that's a later packaging update".

Each row's *Fixed since* is the date that **suite** first carried the
fixed version. For sid that is the fixed version's `first_seen` on
snapshot.debian.org — the day the archive carried it, which can be a
day after the changelog's date. The source package is `mercurial`,
with no epoch; snapshot's URL takes the version as the archive spells
it:

```
~/src/HG-SA-2026-001/scripts/fetch 'https://snapshot.debian.org/mr/package/mercurial/<version>/srcfiles?fileinfo=1'
```

Each file's entries carry an `archive_name` and a `first_seen`. A
security upload's date is the `first_seen` of its `.dsc` in the
`debian-security` archive (trixie's 7.0.1-2+deb13u2: 2026-12-03); a
sid upload's is the one in the `debian` archive.

That dates the upload to unstable, which is **not** forky's
date: the build reaches testing only after the age delay and
autopkgtests, often a week or more later. Never copy sid's date to
forky. forky's date is the UTC day the fixed version entered testing.
The `mercurial <version> MIGRATED to testing` entry on the package
news page narrows it down, but the entry can be dated a day late:

```
~/src/HG-SA-2026-001/scripts/fetch 'https://tracker.debian.org/pkg/mercurial/news/'
```

Confirm the day on snapshot.debian.org, which keeps every past state of
testing. List the versions testing's source index holds at a UTC
timestamp `<ts>` (e.g. `20261210T120000Z`), and bisect until the fixed
version's first appearance falls within one UTC day:

```
~/src/HG-SA-2026-001/scripts/fetch 'https://snapshot.debian.org/archive/debian/<ts>/dists/testing/main/source/Sources.xz' | xz -dc | grep -E '^(Package|Version):' | grep -A1 -x 'Package: mercurial' | grep '^Version:'
```

The index can hold several versions of one source package at once,
older ones first: besides the suite's own it keeps sources that other
packages in testing were built with, a stable release's among them.
Testing has migrated once the fixed version is in the list; the first
line alone says nothing.

If snapshot does not show the migration yet, record the date the run
first saw forky at the fixed version and say so in the verification
log.

sid is the canary — new uploads go to unstable first; forky inherits
via the usual sid → testing migration. The stable suites advance only
via security uploads (a DSA, or a DLA for a suite in LTS) and point
releases.

## Key sources to monitor

| Source | URL |
|---|---|
| Mercurial security page (the advisory index, with the CVE column) | <https://www.mercurial-scm.org/security.html> |
| Mercurial 7.2 release notes | <https://www.mercurial-scm.org/relnotes/7.2.html> |
| Mercurial 7.2.6 announcement | <https://www.mercurial-scm.org/news/2026/0009-release-7.2.6> |
| PyPI — `mercurial` (JSON) | <https://pypi.org/pypi/mercurial/json> |
| oss-security post (link only) | <https://www.openwall.com/lists/oss-security/2026/12/03/15> |
| Debian security tracker — `mercurial` | <https://security-tracker.debian.org/tracker/source-package/mercurial> |
| Debian package news | <https://tracker.debian.org/pkg/mercurial/news/> |
| OpenBSD 8.0 `packages-stable` index | <https://cdn.openbsd.org/pub/OpenBSD/8.0/packages-stable/amd64/> |
| OpenBSD CVS web — the port on `OPENBSD_8_0` | <https://cvsweb.openbsd.org/log/ports/devel/mercurial/Makefile> |
| CVE Services API (JSON — only once a CVE is assigned) | <https://cveawg.mitre.org/api/cve/CVE-…> |
| NixOS security tracker (JS-rendered, link only) | <https://tracker.security.nixos.org/> |

The three mercurial-scm.org pages, the Debian tracker's pages and the
PyPI API are plain HTML or JSON and read fine through WebFetch or
`scripts/fetch`. `www.openwall.com` is not in `scripts/fetch-origins`:
the post is a shorter copy of the announcement, so nothing needs to
re-read it.
Prefer these over JS-rendered SPAs — those return nothing via
WebFetch, and reading one falsely sees "no advisory".

## Build environment

- Hugo **≥ 0.158.0** (PaperMod's minimum); the standard edition
  suffices — no Sass or image processing in this site. Debian apt is
  too old: `go install github.com/gohugoio/hugo@latest`, kept current
  with `gup update` (see `~/src/cve-tracker-template/NEW-TRACKER.md`
  § "Host prerequisites (Debian)").
- Go (any recent version) — for Hugo Modules to pull PaperMod, and to
  build Hugo itself.
- `xz` (Debian package `xz-utils`) on the auto-update host — decompresses
  snapshot.debian.org's past `dists/testing` indexes when dating a
  forky fix.
- The Nix flake provides Hugo, Go, and these for an interactive shell:
  `nix develop` (or `cd` in if direnv is set up). The service unit
  runs on the host `PATH`, though, so the auto-update host still needs
  the apt packages — the `apt install` line in `NEW-TRACKER.md`
  § "Host prerequisites (Debian)" lists them.

## Auto-update worktree

The auto-update job works in a dedicated git worktree at
`~/src/auto-update/HG-SA-2026-001`, checked out on a single long-lived
branch named `auto-update`. A run is three stages: the wrapper merges
`origin/main` forward into that branch, hands off to headless Claude,
which edits the pages and leaves a commit message, and then commits what
changed onto `auto-update` only — never a new branch, switch, push, or
PR. Merges of `auto-update` into `main` are manual.

One-time setup (from the primary checkout at `~/src/HG-SA-2026-001`):

```
git worktree add -b auto-update ~/src/auto-update/HG-SA-2026-001 main
```

The wrapper runs `git fetch origin` and `git merge origin/main` under
`set -eu`, so the repo needs a GitHub `origin` with `main` pushed or every
scheduled run aborts before doing anything. A freshly `git init`'d tracker
must `git remote add origin https://github.com/suominen/HG-SA-2026-001.git` and
`git push -u origin main` before the unit is worth installing.

**The sweep runs the wrapper from the primary checkout, not from the
worktree.**  `ExecStart` points at `<primary>/scripts/auto-update`, and the
wrapper reads its prompt from there too, so what executes is always code you
have reviewed and merged to `main`.  What the agent writes is committed to
`auto-update`, so everything on that branch is untrusted: after merging `origin/main`
forward the wrapper refuses to run unless the worktree is `origin/main`
plus changes under `site/content/` — the headless run may edit only the
`*.md` pages there — and it refuses outright if it was invoked from inside the
worktree at all.  Under `site/content/` it also refuses anything not
named `*.md` (Hugo runs a `_content.gotmpl` there as a template), a
`CLAUDE.md` or `CLAUDE.local.md`, anything dot-named (`.claude/`, `.gitattributes`),
and anything that is not a plain file (a symlink, a nested
repository).  The commit stage holds what the agent left to the same
rules before it commits, and refuses the commit otherwise.  Before any
of that the wrapper checks the two pointers
every git command there runs through: the
worktree's `.git` file must name its entry under
`<primary>/.git/worktrees/`, and that entry must point back at the
worktree and, through its `commondir`, at `<primary>/.git`.  A
worktree with a `.git` directory of its own is refused.  Both pointer
files are read-only in every stage, and the wrapper checks them
again at the start of each.  A wrapper
change therefore takes effect on the next run after you merge it to `main`,
with no re-exec dance.

Under the guards is a kernel-level boundary, without which they are
advisory: they rest on Claude Code's permission rules, and one
command those pass that writes a file (`git log --output` was one)
writes anywhere this user can.  The
wrapper starts each stage as a transient systemd unit of its own
(`systemd-run`), with everything read-only (`ProtectSystem=strict`)
except what that stage must write:

- **prepare** — the worktree and the tracker's own `.git`;
- **agent** — the pages under `site/content/` and the worktree's
  `.scratch/` directory.  Not the rest of the worktree (its
  `.claude/`, `scripts/`, `CLAUDE.md`), and nothing of git's: the
  agent cannot commit, stage, or touch a ref;
- **commit** — the tracker's own `.git`.

A stage does not see the home directory either.  In its place is an
empty read-only one (`TemporaryFileSystem=`) holding only what the
wrapper binds into it: this checkout, the worktree and the user's git
configuration for every stage, and for the agent also the clones in
`scripts/git-clones`, `claude` itself, and of `~/.claude` what
configures Claude Code: `settings.json`, the Markdown at its top, and
the `hooks`, `skills`, `plugins`, `agents`, `commands` and `rules`
directories with what their links lead to (plus a `session-env` and a
`projects` directory of its own).  Nothing else under `~` exists
there: no other project, no other dotfile, no key, none of Claude
Code's history, and not `~/.claude.json`.  `/run/user`, where the
user's bus and agent sockets are, is empty too.  A recipe that starts reading
something new under `~` needs it named: a clone in
`scripts/git-clones`, anything else in the wrapper's `agent_shown`.

Where `.git` is writable, its `hooks`, `config` and `info` are not:
the first two are executable code, and `info/attributes` would apply
to every path in the worktree.  The shared clones are read-only
throughout; units of their own fetch them first
(the `refresh-clone@.service` instances this tracker's unit names).
The headless token's env file is not in any stage's home; the token
itself is in the environment of the agent stage's `claude` process
only, which runs each Bash command under `bubblewrap` without it and
out of sight of that process.  The service unit
that the sweep starts writes nothing: it runs the wrapper, and the
stages' output comes back into its journal.  It still sees the home
directory, read-only and with `InaccessiblePaths` over the credential
files, because the wrapper works out from it what to show each stage.

A run that fails before its commit (the agent out of budget, a
refused commit) commits nothing, and the next run discards what it
left edited, listing it in the journal first.  So does a change made
by hand in the auto-update worktree: do not edit there.

The `~/.claude/projects` the agent's stage gets is a directory of its
own, so it reads no
other project's transcripts or auto-memory there and writes none (the
wrapper switches auto-memory off as well).  Its own transcripts — the
only per-command record of what a run was allowed and refused — are
therefore not under `~/.claude/projects` but under
`~/.local/state/hg-sa-2026-001-tracker-update/`, in a directory named
for the worktree's path, one `.jsonl` per run.
The guard above also refuses to run while any ignored file sits in the
worktree — a gitignored `.claude/settings.local.json` would otherwise
survive `git clean` and grant permissions to every later run, and a
`site/_vendor/` would replace the theme in a build.  So never build or
run the tests in the auto-update worktree: `site/public/` or a
`__pycache__/` there stops the next run until it is removed.

The network is bounded by origin, not by HTTP method: the agent has no
`curl`, only `scripts/fetch`, which contacts just the origins in
`scripts/fetch-origins` (redirect hops included), and WebFetch is
granted for the same hosts.  The list is reviewed code like the rest of
`scripts/`; when a recipe starts reading a new source, add its origin
there, or the run will report it unreachable.  The lookup helpers check
their own arguments too: a base URL must be the real one or a loopback
test server, names keep to a plain character set, and git ignores the
configured commands of any repository named with `-r`.

A refusal is a stop-and-look rather than something to clear reflexively —
it means a file that should only ever arrive by merge was rewritten on the
branch, or one was planted beside it.  The journal lists each file
under the check that caught it; look at every one before doing
anything else (`git -C ~/src/auto-update/<slug> diff origin/main --
<file>` for a tracked file).

To run a refresh immediately (same path the sweep takes):

```
systemctl --user start hg-sa-2026-001-tracker-update.service
```

It is a `oneshot`, so the command blocks until the run finishes;
follow its output with
`journalctl --user -u hg-sa-2026-001-tracker-update`. Run the trackers
**one at a time**, never in parallel — they share the reference clones
under `~/src`.

The tracker has no timer of its own. The `pending-auto-updates` sweep
(`~/src/pending-auto-updates`) starts every active tracker's service in
turn at 05:05 and 17:05 and mails one summary of the runs; a tracker is
active when its worktree exists under `~/src/auto-update/` and its
service unit is installed. Wire it with a relative symlink:

```
ln -sr ~/src/HG-SA-2026-001/systemd/hg-sa-2026-001-tracker-update.service \
       ~/.config/systemd/user/
systemctl --user daemon-reload
```

`~/src/pending-auto-updates/bin/pending-auto-updates -n` then lists the
tracker without running anything. Never add a per-tracker timer: it
would race the sweep on the shared clones, and the sweep's mail reports
any that is enabled.

## Tearing down the auto-update

1. `rm ~/.config/systemd/user/hg-sa-2026-001-tracker-update.service`
2. `systemctl --user daemon-reload`
3. `rm -r ~/.local/state/hg-sa-2026-001-tracker-update` (the runs'
   transcripts), once nothing in them is still wanted

Finally, from `~/src/HG-SA-2026-001`:
`git worktree remove ~/src/auto-update/HG-SA-2026-001` and
`git branch -d auto-update`. Removing the unit without the worktree (or
the reverse) shows up as misconfigured in the next sweep's mail.

## License

The tracker content is licensed under **CC BY 4.0** (see `LICENSE`).
Copyright © 2026 Kimmo Suominen. The site footer credits both the author
and the licence.
