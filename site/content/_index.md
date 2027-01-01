---
title: "HG-SA-2026-001 — Mercurial 7.2.6 security release (4 advisories)"
description: "Mercurial code execution through hg archive, parallel updates, and .hgsub (HG-SA-2026-001 to HG-SA-2026-004), fixed in Mercurial 7.2.6 — upstream Mercurial, Debian, FreeBSD ports, NixOS, OpenBSD ports, and pkgsrc patch status tracker"
layout: "single"
date: 2026-12-03
lastmod: 2027-01-01
cover:
  image: "hg-sa-2026-001-tracker.png"
  alt: "HG-SA-2026-001 — Mercurial 7.2.6 security release tracker"
  hiddenInSingle: true
---

*This tracker is no longer updated.  Upstream Mercurial, Debian sid,
forky and trixie, FreeBSD ports, NixOS 26.11 and unstable, OpenBSD
ports, and pkgsrc ship fixed releases; NixOS 26.05 reached end of
life without the fixes, and Debian 12 (bookworm) had not shipped them
by 2027-01-01.*

## Summary

| Field | Detail |
|---|---|
| Release | Mercurial **7.2.6**, published 2026-12-03 — the only fixed upstream release; older series get none |
| Advisories | Four, HG-SA-2026-001 to HG-SA-2026-004, listed under [Advisories](#advisories). None has a CVE ID |
| Headline | Data crafted by an attacker — a repository, a bundle, or a clone bundle — can run the attacker's code on a client, and on a server that untrusted people can push to. The four bugs can be combined |
| Severity | Not scored. The Mercurial project calls 7.2.6 a critical security release that all users should install immediately |
| Types | Configuration injection and writes outside the working copy through `.hg` paths and symbolic links, an integrity check bypass, a race in symbolic link auditing, and CRLF injection through subrepository URLs |
| Who is exposed | Anyone who clones, pulls, unbundles, or applies patches from a source they do not fully trust, or runs commands such as `hg archive`, `hg cat`, or `hg diff` on revisions from one — see [What each bug needs](#what-each-bug-needs) |
| Credit | Taylor Campbell (NetBSD), Pierre-Yves David (Mercurial), Thomas Chauchefoin (Trail of Bits), and Özgün Kültekin (WakeField) |
| Public exploit | None in the sources read for this page; the release notes describe each attack in outline |
| Related | [CVE-2026-124851][zstd-tracker] (HG-SA-2026-005), the Zstandard decoder leak in Mercurial's bundled zstd, fixed in 7.2.5 |
{.summary}

## Advisories

The [7.2.6 release notes][relnotes] describe all four, and the
project's [security page][hg-security] indexes them. The fixes were
prepared under embargo and [announced][upcoming] earlier the same
week without details.

| Advisory | Bug | Affected | Fixed in |
|---|---|---|---|
| [HG-SA-2026-001][hg-sa-001] | Arbitrary code execution via `hg archive` and others | all versions before 7.2.6 | 7.2.6 |
| [HG-SA-2026-002][hg-sa-002] | Integrity check bypass through cache poisoning | 7.1 to 7.2.5 | 7.2.6 |
| [HG-SA-2026-003][hg-sa-003] | Writing through a symlink during a parallel update | 2.6 to 7.2.5 | 7.2.6 |
| [HG-SA-2026-004][hg-sa-004] | Configuration injection through a malformed `.hgsub` | all versions before 7.2.6 | 7.2.6 |
{.advisories}

Not vulnerable: **7.2.6** and later. The 7.1 series and everything
older get no upstream release; the Mercurial project provides
backported patches to distributions on request.

Mercurial 7.2.5 happens to block the one known way to exploit
HG-SA-2026-002, but does not fix the bug underneath it, and it fixes
none of the other three.

### What each bug needs

- **HG-SA-2026-001** — a changeset holding a file such as `.hg/hgrc`,
  or one written through a symbolic link. Mercurial refuses to check
  such a changeset out, but `hg archive`, archive downloads from
  `hgweb`, and `hg cat --output` wrote the files all the same. A
  directory extracted from such an archive holds a `.hg/`, so running
  `hg` in it reads the attacker's configuration, which can load their
  hooks and extensions.
- **HG-SA-2026-001, exchange** — pull, unbundle, stream clone, and
  local clone accepted these changesets and passed them on, so a
  server could relay them to its users without ever checking them
  out.
- **HG-SA-2026-002** — a crafted bundle, applied by a command that
  also uses the content in the same process. `hg clone`, `hg pull -u`,
  and `hg unbundle -u` are the main ways in: Mercurial checks out
  content that was never validated. On a server, hooks that validate
  a push can be shown content other than what is stored.
- **HG-SA-2026-003** — updating to a malicious changeset with parallel
  workers, `hg clone` included. The changeset stretches a short race
  in the check for symbolic links until it wins reliably, and a file
  is written through a link: into `.hg/hgrc`, or outside the working
  copy.
- **HG-SA-2026-004** — a subrepository URL with a line break in
  `.hgsub`. The revision does not need to be checked out: `hg diff
  --change`, `hg log --patch`, or `hg cat --rev` on it is enough, also
  through hglib and command server clients. It works on Windows too.
- **HG-SA-2026-004, clone and share** — `hg clone` of a local path
  with a line break in it, or `hg share` from a repository whose
  default path has one. These are much harder to exploit.

## Patch status

A row is **Fixed** once its Mercurial carries the fix for every
advisory that applies to its version — 7.2.6 or later, or a
distribution package with the patches backported. A package with only
some of the fixes stays vulnerable.

A row marked **Staged** has the fixes committed but not yet
delivered: the update is waiting on a build, a merge, or a channel
release. A host on it is still vulnerable until the update arrives
and is installed.

*Current version* is what the release shipped on 2027-01-01, when
this page was last updated; *First fixed* is
the first build that carried the fixes, and *Fixed since* the date it
became available.

| Distribution | Release | Current version | First fixed | Fixed since | Status |
|---|---|---|---|---|---|
| Mercurial | 7.2 series | `7.2.6` | `7.2.6` | 2026-12-03 | :white_check_mark: Fixed |
| Debian | sid (unstable) | `7.2.6-2` | `7.2.6-1` | 2026-12-03 | :white_check_mark: Fixed |
| Debian | forky (testing) | `7.2.6-2` | `7.2.6-2` | 2026-12-16 | :white_check_mark: Fixed |
| Debian | 13 (trixie) | `7.0.1-2+deb13u2` | `7.0.1-2+deb13u2` | 2026-12-03 | :white_check_mark: Fixed — DSA-6679-1 |
| Debian | 12 (bookworm) | `6.3.2-1+deb12u1` | — | — | :x: Vulnerable |
| FreeBSD ports | `main` | `7.2.6` | `7.2.6` | 2026-12-06 | :white_check_mark: Fixed |
| FreeBSD ports | `2026Q4` | `7.2.6` | `7.2.6` | 2026-12-06 | :white_check_mark: Fixed |
| NixOS | `nixos-unstable` | `7.2.6` | `7.2.6` | 2026-12-25 | :white_check_mark: Fixed |
| NixOS | `nixos-unstable-small` | `7.2.6` | `7.2.6` | 2026-12-24 | :white_check_mark: Fixed |
| NixOS | `nixos-26.11` | `7.2.6` | `7.2.6` | 2026-12-31 | :white_check_mark: Fixed |
| NixOS | `nixos-26.11-small` | `7.2.6` | `7.2.6` | 2026-12-31 | :white_check_mark: Fixed |
| NixOS | `nixos-26.05` | `7.1.2` | — | — | :x: Vulnerable |
| NixOS | `nixos-26.05-small` | `7.1.2` | — | — | :x: Vulnerable |
| nixpkgs | `master` branch | `7.2.6` | `7.2.6` | 2026-12-24 | :white_check_mark: Fixed |
| nixpkgs | `release-26.11` branch | `7.2.6` | `7.2.6` | 2026-12-31 | :white_check_mark: Fixed |
| nixpkgs | `release-26.05` branch | `7.1.2` | — | — | :x: Vulnerable |
| nixpkgs | `nixpkgs-26.11` | `7.2.6` | `7.2.6` | 2027-01-01 | :white_check_mark: Fixed — channel for non-NixOS Nix users |
| nixpkgs | `nixpkgs-unstable` | `7.2.6` | `7.2.6` | 2026-12-25 | :white_check_mark: Fixed — channel for non-NixOS Nix users |
| OpenBSD ports | `-current` | `7.2.6` | `7.2.6` | 2026-12-03 | :white_check_mark: Fixed |
| OpenBSD ports | 8.0 `-stable` | `7.2.6` | `7.2.6` | 2026-12-04 | :white_check_mark: Fixed |
| pkgsrc | `pkgsrc-current` | `py314-mercurial-7.2.6` | `py314-mercurial-7.2.6` | 2026-12-03 | :white_check_mark: Fixed |
| pkgsrc | `pkgsrc-2026Q4` | `py314-mercurial-7.2.6` | `py314-mercurial-7.2.6` | — | :white_check_mark: Fixed — since the branch was cut |
| pkgsrc | `pkgsrc-2026Q3` | `py313-mercurial-7.2.6` | `py313-mercurial-7.2.6` | 2026-12-05 | :white_check_mark: Fixed |
{.distros}

### Mercurial

Mercurial fixed the current 7.2 series only. A host on 7.1 or older
gets no upstream release: it has to move to 7.2.6, or rely on its
distribution's backports.

Upgrading does not repair what an earlier version already produced or
accepted:

- An archive made before the upgrade can still hold a `.hg/hgrc`. Do
  not run `hg` inside archives of untrusted repositories made by an
  earlier version, and extract them with a tool that refuses to write
  through symbolic links.
- Patches from `hg export` and `hg diff` can still write through
  symbolic links when another tool applies them. `hg import` refuses
  such writes; GNU `patch` does not.
- A server with `web.archivesubrepos` enabled should turn it off even
  on 7.2.6: the project says it should stay off until a future
  security release.

### Debian

The [Debian security tracker][debian-src] is the authoritative source
for per-suite status. The advisories have no CVE IDs, so it follows
them under temporary names on the `mercurial` source package's page.

- **trixie** was fixed by [DSA-6679-1][dsa-6679], which backports the
  fixes for HG-SA-2026-001, HG-SA-2026-003, and HG-SA-2026-004 onto
  7.0.1. HG-SA-2026-002 does not affect 7.0.
- **sid** and **forky** are both fixed: forky's build has completed
  the usual unstable-to-testing migration and matches sid.
- **bookworm** is on the 6.3 series, which only a security upload
  with backported patches can fix. None had been made by 2027-01-01:
  check the security tracker for its state since, and until it lists
  bookworm as fixed, apply the [Mitigation](#mitigation) settings.

### FreeBSD ports

The port is `devel/mercurial`. Both `main` and the `2026Q4` quarterly
branch, which the default package set builds from, carry 7.2.6.
Binary packages follow the ports tree by a few days.

FreeBSD's vulnerability database (VuXML) has no entry for these
advisories, so `pkg audit` does not flag an installed `mercurial`.

### NixOS

nixpkgs builds Mercurial from a single expression,
`pkgs/by-name/me/mercurial/package.nix`.

The 7.2.6 update is on `master`, and every unstable channel —
`nixos-unstable`, `nixos-unstable-small`, and `nixpkgs-unstable` —
publishes a build carrying it. The 26.11 backport is on
`release-26.11` and in all three of its channels: `nixos-26.11`,
`nixos-26.11-small`, and `nixpkgs-26.11`.

NixOS 26.05 reached end of life on 2026-12-31 on the 7.1 series,
with none of the fixes backported. No fix is coming — a host still
on it should upgrade to NixOS 26.11.

`nixpkgs-unstable` and `nixpkgs-26.11` are the channels for Nix users
outside NixOS — on macOS or another Linux distribution; `nixpkgs-26.11`
publishes `release-26.11`, on its own schedule. A channel row's *Fixed
since* is the date that channel published its first release containing
the fix; a branch row's is the date the fix was merged into that branch.

#### Flake users

A flake input such as `github:NixOS/nixpkgs/nixos-unstable` follows
the branch of that name, which moves with the channel — so the
channel's row answers for it. An input on `master` or `release-26.11`
gets the fix as soon as it lands there, before any channel publishes
it.

### OpenBSD ports

The port is `devel/mercurial`. Both `-current` and the 8.0 `-stable`
branch moved to 7.2.6 within hours of the release, and `-stable`'s
`packages-stable` set carries a rebuilt package too.

Packages follow the ports tree. On `-current`, `pkg_add -u` brings
7.2.6 with the first package snapshot built after the port's update,
which can be days later. On 8.0, `pkg_add -u` installs the fixed
package directly.

### pkgsrc

The pkgsrc tree (NetBSD's package collection, also used on SmartOS,
macOS via pkgin, and elsewhere) builds Mercurial as
`devel/py-mercurial`; `devel/mercurial` is the meta-package that
pulls it in. The package name starts with the Python version it is
built for.

Both `pkgsrc-current` and `pkgsrc-2026Q4`, the current quarterly
branch, carry 7.2.6. The branch was cut after the update was imported
and has carried it from the start.

`pkgsrc-2026Q3`, which it superseded, received the update before the
cut, via pull-up ticket #7426. It gets no further fixes — a host
still on it should move to `pkgsrc-2026Q4`.

The identifier carries an `nbN` suffix when the package's
`PKGREVISION` is set; that revision bumps for many reasons besides
security patches, so by itself it says nothing about these
advisories.

## Detection

Check the version. 7.2.6 or later is fixed; an older distribution
build is fixed only once the table above says so.

```bash
hg version
```

Distribution packages keep the upstream version and bump their own
revision for a backport. The installed package version is what to
compare against the table — on Debian:

```bash
dpkg-query -W -f='${Version}\n' mercurial
```

On FreeBSD:

```bash
pkg query %v mercurial
```

On OpenBSD:

```bash
pkg_info -e 'mercurial-*'
```

On pkgsrc, where the name starts with the Python version:

```bash
pkg_info -e 'py*-mercurial'
```

On NixOS, `hg version` above reports the version built into the
profile or system closure; compare it with the channel's row.

To look for `.hg` paths already stored in a repository, the release
notes give this command. It does not detect files written through
symbolic links:

```bash
hg manifest --all | grep -iE '(^|/)\.hg\.?(/|$)'
```

After upgrading, a command that aborts with `path contains illegal
component: .hg/...` means the repository holds a malicious changeset
that was accepted before the upgrade.

## Mitigation

The real fix is Mercurial 7.2.6, or a distribution package with the
patches. Until one is installed, the release notes list what reduces
exposure for each advisory.

For HG-SA-2026-001:

- Do not run `hg archive` or `hg cat --output` on revisions from a
  source you do not trust.
- On a server, leave archive downloads (`web.allow-archive`) off for
  repositories that untrusted people can push to. They are off by
  default.

For HG-SA-2026-002, reject such bundles by checking the content used
to compute deltas; pulls and unbundles get slower:

```ini
[storage]
revlog.validate-delta-base = yes
```

Otherwise, update the working copy in a separate command: `hg pull`
then `hg update` rather than `hg pull -u`, and `hg clone -U` then
`hg update` rather than `hg clone`. This does not protect in-process
hooks that run during the pull itself.

Turning clone bundles off removes one way in when cloning from a
server you trust whose clone bundles are hosted elsewhere:

```ini
[ui]
clonebundles = no
```

For HG-SA-2026-003, either of these; updates get slower. Before
Mercurial 4.6 the second is `worker.numcpus = 1`:

```ini
[experimental]
merge.checkpathconflicts = yes
```

```ini
[worker]
enabled = no
```

For HG-SA-2026-004, turn Mercurial subrepositories off unless you
need them (the options exist since 4.4.1; `subrepos.allowed = no`
turns every kind off), and make sure scripts never pass a path with a
line break to `hg clone` or `hg share`:

```ini
[subrepos]
hg:allowed = no
```

A configuration change only limits exposure; the remedy is a
Mercurial build with the fixes.

## Verification log

Every verdict in the table above is backed by a checkable source. This
log records the provenance — the advisory, repository index, or git
reference that established each fact — so any row can be audited or
reproduced. Most readers never need it.

{{< details summary="Full verification log" >}}
#### Upstream

- **Mercurial release notes** ([`relnotes/7.2.html`][relnotes], the
  7.2.6 section):
  - The source for each advisory's description, affected versions,
    workarounds, and credit.
  - HG-SA-2026-002 was introduced in 7.1 by `e5f96573f1ed`; a 7.2.5
    change, `dcce5189661e`, blocks the known attack by accident.
  - "No new upstream releases are planned for older lines", with
    backported patches for distributions on request.
- **Mercurial security page** ([`security.html`][hg-security]):
  - Lists HG-SA-2026-001 to HG-SA-2026-004 with no CVE ID, each fixed
    in 7.2.6.
  - HG-SA-2026-005 is CVE-2026-124851, fixed in 7.2.5.
- **Mercurial 7.2.6 announcement** ([news item][announce]):
  - The source for who is exposed and for the `web.archivesubrepos`
    warning, which the release notes do not carry.
  - A shorter version went to oss-security on 2026-12-03, without
    that warning.
- **Mercurial releases** (PyPI's JSON API for `mercurial`):
  - 7.2.6's files were uploaded on 2026-12-03, the upstream row's
    *Fixed since*; the release notes give the same date.
  - *Current version* is the newest 7.2 release there.

#### Distributions

- **Debian** (security tracker, `mercurial` source-package page;
  *Current version* from `scripts/debian-versions`):
  - Four temporary entries, one per advisory, each listing trixie as
    fixed in 7.0.1-2+deb13u2 and unstable as fixed in 7.2.6-1.
  - DSA-6679-1 covers trixie. 7.0.1-2+deb13u1 carries the three
    backports; 7.0.1-2+deb13u2 follows up on HG-SA-2026-001 and
    HG-SA-2026-003 and fixes regressions.
  - Both trixie uploads were first seen on snapshot.debian.org's
    `debian-security` archive on 2026-12-03.
  - 7.2.6-1 reached the unstable archive on 2026-12-03, per
    snapshot.debian.org's `debian`-archive `first_seen`.
  - `forky`'s build (`7.2.6-2`) migrated to testing within
    2026-12-16 UTC, per bisection of snapshot.debian.org's testing
    `Sources` index — that row's *Fixed since*.
  - bookworm is fixed under the HG-SA-2026-002 entry (6.3 predates
    the bug) and vulnerable under the other three.
- **FreeBSD ports** (local clone, `scripts/freebsd-ports-versions`):
  - `devel/mercurial` on `origin/main` and `origin/2026Q4`; no file
    in the port names a tracked advisory.
  - `main` reached 7.2.6 in commit `c9ef5bd0bb3a`, dated 2026-12-06 —
    that row's *Fixed since*.
  - `2026Q4` reached 7.2.6 via the merge from head in commit
    `27592cbb5829`, dated 2026-12-06 — that row's *Fixed since*.
  - `security/vuxml/vuln/2026.xml` on `origin/main` has no entry
    naming one either.
- **NixOS channels** (local nixpkgs clone at each channel's revision,
  `scripts/nixpkgs-versions`):
  - Versions read from `pkgs/by-name/me/mercurial/package.nix`; no
    file under `pkgs/by-name/me/mercurial` names a tracked advisory.
  - `nixos-unstable-small` first shipped the fix as release
    `nixos-27.05pre1151005.6303457f2fb1`.
  - `nixos-unstable` first shipped the fix as release
    `nixos-27.05pre1151249.cdaea047fcab`.
  - `nixos-26.11` first shipped the fix as release
    `nixos-26.11.4395.32495c760d5d`.
  - `nixos-26.11-small` first shipped the fix as release
    `nixos-26.11.4391.6d254c3056b0`.
- **NixOS security tracker** ([tracker.security.nixos.org][nixos-sec])
  — a JS-rendered application; linked for readers, not read by this
  tracker.
- **nixpkgs branches** (local clone, `scripts/nixpkgs-versions`):
  - `master`, `release-26.11`, and `release-26.05` read the same way
    as the channels.
  - Mercurial reached 7.2.6 on `origin/staging` through
    `736aa08505bf` on 2026-12-04, and on `origin/staging-26.11` through
    `ad3e220930d6` on 2026-12-05.
  - It reached `origin/staging-next` through the merge from `staging`,
    `5215b7debe67`, on 2026-12-12, and `origin/staging-next-26.11`
    through the merge from `staging-26.11`, `8d0d0214eb44`, on
    2026-12-24.
  - It reached `origin/master` through the merge from `staging-next`,
    `6303457f2fb1`, on 2026-12-24.
  - It reached `origin/release-26.11` through the merge from
    `staging-next-26.11`, `6d254c3056b0`, on 2026-12-31.
  - `origin/release-26.05`, `origin/staging-next-26.05` and
    `origin/staging-26.05` were all still on the 7.1 series, with no
    patch naming a tracked advisory, when NixOS 26.05 reached end of
    life on 2026-12-31.
- **nixpkgs-unstable, nixpkgs-26.11** (local nixpkgs clone,
  `scripts/nixpkgs-versions`):
  - Both read the same way as the NixOS channels.
  - `nixpkgs-unstable` first shipped the fix as release
    `nixpkgs-27.05pre1151133.c6886d43ba48`.
  - `nixpkgs-26.11` first shipped the fix as release
    `nixpkgs-26.11pre1133933.32495c760d5d`.
- **OpenBSD ports** (local clone, `scripts/openbsd-ports-versions`;
  the 8.0 package index on `cdn.openbsd.org`):
  - `devel/mercurial` on `origin/master` reached 7.2.6 in commit
    `8043ff7ff6e`, dated 2026-12-03 — the `-current` row's *Fixed
    since*.
  - The `OPENBSD_8_0` branch's Makefile reached 7.2.6 in revision
    1.142.2.1, dated 2026-12-03, per the CVS web.
  - `packages-stable/amd64/` first carried `mercurial-7.2.6.tgz` with
    the date 2026-12-04 — the 8.0 `-stable` row's *Fixed since*.
- **pkgsrc** (local clone, `scripts/pkgsrc-versions`, which prints
  `?` for this package; the version read from its Makefiles):
  - `devel/py-mercurial` on `origin/trunk`, `origin/pkgsrc-2026Q4`
    and `origin/pkgsrc-2026Q3`; the version is `VERSION` in
    `version.mk`.
  - `origin/trunk` reached 7.2.6 in commit `d63c034d6764`, dated
    2026-12-03 — the `pkgsrc-current` row's *Fixed since*.
  - `origin/pkgsrc-2026Q4` was cut from `origin/trunk` at
    `3bea2b3ef121`, which contains that commit and builds
    `py314-mercurial-7.2.6`; its first own commit, `b2f8eccced0d`, is
    dated 2026-12-26.
  - `origin/pkgsrc-2026Q3` reached 7.2.6 in commit `5d9c87306db4`,
    dated 2026-12-05 (pull-up ticket #7426) — that row's *Fixed
    since*.
  - No patch on any of the three branches names a tracked advisory.
  - The Python default is 3.14 on `origin/trunk` and
    `origin/pkgsrc-2026Q4`, and 3.13 on `origin/pkgsrc-2026Q3`.
{{< /details >}}

## References

| Source | URL |
|---|---|
| [Mercurial 7.2.6 announcement][announce] | <https://www.mercurial-scm.org/news/2026/0009-release-7.2.6> |
| [Mercurial 7.2 release notes][relnotes] | <https://www.mercurial-scm.org/relnotes/7.2.html> |
| [Mercurial security advisories][hg-security] | <https://www.mercurial-scm.org/security.html> |
| [Upcoming security release (pre-announcement)][upcoming] | <https://www.mercurial-scm.org/news/2026/0008-upcoming-7.2.6.html> |
| [oss-security — Mercurial 7.2.6 critical security release][oss-sec] | <https://www.openwall.com/lists/oss-security/2026/12/03/15> |
| [Debian security tracker — `mercurial`][debian-src] | <https://security-tracker.debian.org/tracker/source-package/mercurial> |
| [Debian DSA-6679-1][dsa-6679] | <https://security-tracker.debian.org/tracker/DSA-6679-1> |
| [FreeBSD ports — `devel/mercurial`][freebsd-port] | <https://cgit.freebsd.org/ports/tree/devel/mercurial> |
| [NixOS security tracker][nixos-sec] | <https://tracker.security.nixos.org/> |
| [OpenBSD ports — `devel/mercurial` (GitHub mirror)][openbsd-port] | <https://github.com/openbsd/ports/tree/master/devel/mercurial> |
| [pkgsrc — `devel/py-mercurial` (GitHub mirror)][pkgsrc-hg] | <https://github.com/NetBSD/pkgsrc/tree/trunk/devel/py-mercurial> |
| [CVE-2026-124851 tracker — Zstandard decoder leak][zstd-tracker] | <https://kimmo.cloud/CVE-2026-124851/> |
{.references}

[announce]:     https://www.mercurial-scm.org/news/2026/0009-release-7.2.6
[upcoming]:     https://www.mercurial-scm.org/news/2026/0008-upcoming-7.2.6.html
[relnotes]:     https://www.mercurial-scm.org/relnotes/7.2.html
[hg-security]:  https://www.mercurial-scm.org/security.html
[hg-sa-001]:    https://www.mercurial-scm.org/security.html#HG-SA-2026-001
[hg-sa-002]:    https://www.mercurial-scm.org/security.html#HG-SA-2026-002
[hg-sa-003]:    https://www.mercurial-scm.org/security.html#HG-SA-2026-003
[hg-sa-004]:    https://www.mercurial-scm.org/security.html#HG-SA-2026-004
[oss-sec]:      https://www.openwall.com/lists/oss-security/2026/12/03/15
[debian-src]:   https://security-tracker.debian.org/tracker/source-package/mercurial
[dsa-6679]:     https://security-tracker.debian.org/tracker/DSA-6679-1
[freebsd-port]: https://cgit.freebsd.org/ports/tree/devel/mercurial
[nixos-sec]:    https://tracker.security.nixos.org/
[openbsd-port]: https://github.com/openbsd/ports/tree/master/devel/mercurial
[pkgsrc-hg]:    https://github.com/NetBSD/pkgsrc/tree/trunk/devel/py-mercurial
[zstd-tracker]: https://kimmo.cloud/CVE-2026-124851/
