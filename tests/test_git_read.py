"""Tests for scripts/git-read, the agent's only way to run git.

git-read runs one read-only git subcommand, in the current directory
or in a clone listed in `git-clones` beside it, and passes on only
the options it knows.  It replaces prefix rules such as
`Bash(git log:*)`, which could not keep out `--output=<file>` (a
write anywhere the user can write), `git diff --no-index` (a read of
any two paths) or `git grep -O<cmd>` (command execution).
"""

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, os.pardir, "scripts")


# For the tests' own git calls: nothing of the caller's git
# environment or configuration, so a GIT_DIR set by a hook that runs
# the tests cannot lead a commit into the caller's repository.
GIT_ENV = {"PATH": os.environ["PATH"], "HOME": os.devnull,
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "user.name=T", "-c", "user.email=t@example.org",
         "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false",
         "-c", "tag.gpgsign=false"] + list(args),
        cwd=cwd, check=True, capture_output=True, text=True, env=GIT_ENV,
        timeout=60).stdout


def plain_git(*args, **kwargs):
    """git as a run without git-read would have it: the control."""
    return subprocess.run(["git"] + list(args), capture_output=True,
                          text=True, env=GIT_ENV, timeout=60, **kwargs)


class GitReadCase(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="git-read-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = os.path.join(self.tmp, "home")
        self.clone = os.path.join(self.home, "src", "clone")
        self.other = os.path.join(self.home, "src", "other")
        self.work = os.path.join(self.home, "work")
        self.code = os.path.join(self.home, "code", "scripts")
        os.makedirs(self.code)
        self.script = os.path.join(self.code, "git-read")
        shutil.copy(os.path.join(SCRIPTS, "git-read"), self.script)
        self.write_list("# The clones\n\n~/src/clone\n")
        for repo in (self.clone, self.other, self.work):
            os.makedirs(repo)
            git(repo, "init", "--quiet")
            with open(os.path.join(repo, "file.txt"), "w") as f:
                f.write("one\nVERSION=1\n")
            git(repo, "add", "file.txt")
            git(repo, "commit", "--quiet", "-m", "First subject")
            git(repo, "tag", "-a", "-m", "v1", "v1")
            with open(os.path.join(repo, "file.txt"), "w") as f:
                f.write("one\nVERSION=2\n")
            git(repo, "commit", "--quiet", "-a", "-m", "Second subject")
        # The unlisted repository is told apart by its content.
        with open(os.path.join(self.other, "file.txt"), "w") as f:
            f.write("one\nVERSION=3\n")
        git(self.other, "commit", "--quiet", "-a", "-m", "Third subject")
        self.secret = os.path.join(self.home, "secret")
        with open(self.secret, "w") as f:
            f.write("TOP-SECRET\n")

    def write_list(self, text):
        with open(os.path.join(self.code, "git-clones"), "w") as f:
            f.write(text)

    def run_read(self, *args, cwd=None, env=None):
        full = {"HOME": self.home, "PATH": os.environ["PATH"]}
        full.update(env or {})
        return subprocess.run(
            [self.script] + list(args), cwd=cwd or self.work, env=full,
            capture_output=True, text=True, timeout=60)

    def ok(self, *args, **kwargs):
        res = self.run_read(*args, **kwargs)
        self.assertEqual(res.returncode, 0, res)
        return res.stdout

    def tree(self):
        """Every path outside the .git directories, files with content."""
        found = {}
        for top, dirs, files in os.walk(self.tmp):
            if ".git" in dirs:
                dirs.remove(".git")
            for name in dirs:
                found[os.path.join(top, name)] = None
            for name in files:
                path = os.path.join(top, name)
                if os.path.islink(path):
                    found[path] = os.readlink(path)
                else:
                    with open(path, "rb") as f:
                        found[path] = f.read()
        return found

    def refs(self):
        return [git(r, "for-each-ref")
                for r in (self.clone, self.other, self.work)]

    def refused(self, *args, mention=None, **kwargs):
        """A refusal: exit 2, no output, nothing created anywhere."""
        before = self.tree()
        refs = self.refs()
        res = self.run_read(*args, **kwargs)
        self.assertEqual(res.returncode, 2, res)
        self.assertEqual(res.stdout, "", res)
        self.assertIn("git-read: ", res.stderr)
        if mention is not None:
            self.assertIn(mention, res.stderr)
        self.assertNotIn("TOP-SECRET", res.stderr)
        self.assertEqual(self.tree(), before, args)
        self.assertEqual(self.refs(), refs)
        return res


class ReadsTest(GitReadCase):
    """The shapes the recipes and the runs' transcripts use."""

    def test_log_in_the_current_directory(self):
        self.assertEqual(self.ok("log", "-1", "--format=%s"),
                         "Second subject\n")
        self.assertEqual(
            self.ok("log", "--oneline", "-5").count("\n"), 2)

    def test_log_in_a_listed_clone(self):
        out = self.ok("-C", self.clone, "log", "--format=%h %cd %s",
                      "--date=short", "--first-parent", "v1..main", "--",
                      "file.txt", cwd=self.tmp)
        self.assertIn("Second subject", out)
        self.assertNotIn("First subject", out)

    def test_log_pickaxe_and_grep(self):
        out = self.ok("-C", self.clone, "log", "--format=%s", "-G",
                      "^VERSION=2", "main", "--", "file.txt")
        self.assertEqual(out, "Second subject\n")
        out = self.ok("-C", self.clone, "log", "--format=%s",
                      "--grep=First", "--grep=nothing")
        self.assertEqual(out, "First subject\n")

    def test_show_a_file_at_a_revision(self):
        self.assertEqual(self.ok("-C", self.clone, "show", "v1:file.txt"),
                         "one\nVERSION=1\n")

    def test_diff_and_status_in_the_worktree(self):
        with open(os.path.join(self.work, "file.txt"), "a") as f:
            f.write("three\n")
        self.assertIn("+three", self.ok("diff"))
        self.assertIn("file.txt", self.ok("diff", "--stat"))
        self.assertIn("+three", self.ok("diff", "--", "file.txt"))
        self.assertIn("+VERSION=2", self.ok("diff", "v1", "HEAD"))
        self.assertEqual(self.ok("status", "--short"), " M file.txt\n")
        self.assertIn("modified", self.ok("status"))

    def test_describe_for_each_ref_merge_base_rev_parse(self):
        self.assertEqual(
            self.ok("-C", self.clone, "describe", "--tags", "--abbrev=0",
                    "main"), "v1\n")
        self.assertEqual(
            self.ok("-C", self.clone, "for-each-ref", "--sort=-v:refname",
                    "--format=%(refname:short)", "refs/tags/v*"), "v1\n")
        head = git(self.clone, "rev-parse", "main")
        self.assertEqual(self.ok("-C", self.clone, "rev-parse", "main"),
                         head)
        self.assertEqual(
            self.ok("-C", self.clone, "rev-parse", "--verify", "--quiet",
                    "main"), head)
        self.ok("-C", self.clone, "merge-base", "--is-ancestor", "v1",
                "main")
        self.assertIn("blob", self.ok("-C", self.clone, "ls-tree", "-r",
                                      "main"))
        self.assertEqual(
            self.ok("-C", self.clone, "cat-file", "-t", "main"),
            "commit\n")
        self.assertEqual(
            self.ok("-C", self.clone, "cat-file", "-p", "v1:file.txt"),
            "one\nVERSION=1\n")

    def test_grep_with_clustered_flags(self):
        self.assertEqual(
            self.ok("-C", self.clone, "grep", "-ni", "version", "main",
                    "--", "file.txt"), "main:file.txt:2:VERSION=2\n")
        self.assertEqual(
            self.ok("-C", self.clone, "grep", "-c", "-e", "VERSION", "v1"),
            "v1:file.txt:1\n")

    def test_git_exit_status_and_message_pass_through(self):
        res = self.run_read("-C", self.clone, "merge-base", "--is-ancestor",
                            "main", "v1")
        self.assertEqual(res.returncode, 1, res)
        res = self.run_read("-C", self.clone, "rev-parse", "--verify",
                            "--quiet", "no-such-ref")
        self.assertEqual(res.returncode, 1, res)
        res = self.run_read("show", "no-such-ref:file.txt")
        self.assertEqual(res.returncode, 128, res)
        self.assertIn("no-such-ref", res.stderr)

    def test_tag_and_branch_only_list(self):
        self.assertEqual(self.ok("-C", self.clone, "tag", "--contains",
                                 "v1"), "v1\n")
        git(self.clone, "update-ref", "refs/remotes/origin/main", "main")
        self.assertEqual(self.ok("-C", self.clone, "branch", "-r").strip(),
                         "origin/main")
        # A name is a pattern to list by, never a ref to create.
        self.assertEqual(self.ok("-C", self.clone, "tag", "new"), "")
        self.assertEqual(self.ok("-C", self.clone, "branch", "new"), "")
        self.assertEqual(self.ok("tag", "new"), "")
        self.assertEqual(self.ok("branch", "new", "v1"), "")
        for repo in (self.clone, self.work):
            self.assertNotIn("new", git(repo, "for-each-ref"))

    def test_help(self):
        self.assertIn("Usage:", self.ok("-h"))


class RefusalsTest(GitReadCase):
    def test_output_option(self):
        target = os.path.join(self.work, "planted")
        for sub in ("log", "show", "diff"):
            for opt in (["--output=" + target], ["--output", target],
                        ["--outp=" + target], ["--out", target]):
                self.refused(sub, *opt, mention=opt[0])
                self.refused("-C", self.clone, sub, *opt)
        self.assertFalse(os.path.exists(target))

    def test_an_option_after_a_revision_is_still_checked(self):
        target = os.path.join(self.work, "planted")
        for sub in ("log", "show"):
            self.refused(sub, "HEAD", "--output=" + target)
            for opt in ("-G", "-S", "-n"):
                self.refused(sub, opt, "--output=" + target)
        for opt in ("-e", "-A", "-B", "-C", "-m"):
            self.refused("grep", opt, "--no-index", "TOP", self.secret)
        self.refused("grep", "-e", "-O" + target)
        self.assertFalse(os.path.exists(target))

    def test_a_separator_given_as_an_option_value(self):
        # git reads the -- as the pattern, and the next word as an
        # option again.
        target = os.path.join(self.work, "planted")
        marker = os.path.join(self.tmp, "ran")
        prog = os.path.join(self.tmp, "prog")
        with open(prog, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(prog, 0o755)
        for opt in ("-G", "-S", "-n"):
            for sub in ("log", "show"):
                self.refused(sub, opt, "--", "--output=" + target)
        for opt in ("-e", "-A", "-B", "-C", "-m"):
            self.refused("grep", opt, "--", "-O" + prog, "one")
            self.refused("grep", opt, "--", "--no-index", "TOP",
                         self.secret)
            self.refused("grep", "-e", "one", opt, "--", "-O" + prog)
        for opt in ("--contains", "--no-contains", "--merged",
                    "--no-merged", "--points-at"):
            for sub in ("branch", "tag", "for-each-ref"):
                self.refused(sub, opt, "--", "-d", "v1")
                self.refused(sub, opt, "--shell")
        self.assertFalse(os.path.exists(target))
        self.assertFalse(os.path.exists(marker))

    def test_separate_option_values(self):
        self.assertEqual(self.ok("grep", "-h", "-e", "VERSION", "--",
                                 "file.txt"), "VERSION=2\n")
        self.assertEqual(self.ok("grep", "-h", "-A", "1", "one"),
                         "one\nVERSION=2\n")
        self.assertEqual(self.ok("log", "-n", "1", "--format=%s", "--",
                                 "file.txt"), "Second subject\n")
        self.assertEqual(self.ok("tag", "--contains", "v1"), "v1\n")
        self.assertEqual(self.ok("tag", "--contains"), "")
        self.assertEqual(
            self.ok("for-each-ref", "--format=%(refname)", "--merged",
                    "v1", "refs/tags"), "refs/tags/v1\n")

    def test_file_monitor_program_does_not_run(self):
        marker = os.path.join(self.tmp, "ran")
        prog = os.path.join(self.tmp, "prog")
        with open(prog, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(prog, 0o755)
        for repo in (self.work, self.clone):
            git(repo, "config", "core.fsmonitor", prog)
            plain_git("-C", repo, "status")
            self.assertTrue(os.path.exists(marker), "no monitor was run")
            os.unlink(marker)
        self.ok("status")
        self.ok("diff")
        self.ok("-C", self.clone, "status")
        self.assertFalse(os.path.exists(marker))

    def test_signature_checks_run_no_program(self):
        marker = os.path.join(self.tmp, "ran")
        prog = os.path.join(self.tmp, "prog")
        with open(prog, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\nexit 1\n" % marker)
        os.chmod(prog, 0o755)
        commit = git(self.clone, "cat-file", "commit", "main")
        head, body = commit.split("\n\n", 1)
        signed = (head + "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n"
                  " AAAA\n -----END PGP SIGNATURE-----\n\n" + body)
        rev = plain_git("-C", self.clone, "hash-object", "-t", "commit",
                        "-w", "--stdin", input=signed,
                        check=True).stdout.strip()
        git(self.clone, "config", "gpg.program", prog)
        git(self.clone, "config", "log.showSignature", "true")
        plain_git("-C", self.clone, "log", "-1", rev)
        self.assertTrue(os.path.exists(marker), "no signature check ran")
        os.unlink(marker)
        self.assertIn("Second subject",
                      self.ok("-C", self.clone, "log", "-1", rev))
        self.assertIn("Second subject",
                      self.ok("-C", self.clone, "show", "-s", rev))
        for fmt in ("--format=%G?", "--pretty=%h %GS",
                    "--format=format:%GK"):
            self.refused("-C", self.clone, "log", "-1", fmt, rev)
            self.refused("-C", self.clone, "show", "-s", fmt, rev)
        for sub in ("for-each-ref", "tag", "branch"):
            self.refused("-C", self.clone, sub,
                         "--format=%(refname) %(signature:grade)")
        self.assertFalse(os.path.exists(marker))

    def test_diff_leaves_the_index_alone_and_runs_no_hook(self):
        marker = os.path.join(self.tmp, "ran")
        hook = os.path.join(self.work, ".git", "hooks", "post-index-change")
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(hook, 0o755)
        index = os.path.join(self.work, ".git", "index")
        path = os.path.join(self.work, "file.txt")

        def stale(seconds):
            os.utime(path, (seconds, seconds))
            with open(index, "rb") as f:
                return f.read()

        before = stale(1000000000)
        plain_git("-C", self.work, "diff", "--stat")
        self.assertTrue(os.path.exists(marker), "plain diff ran no hook")
        with open(index, "rb") as f:
            self.assertNotEqual(f.read(), before)
        os.unlink(marker)
        before = stale(1100000000)
        self.assertEqual(self.ok("diff", "--stat"), "")
        self.assertEqual(self.ok("diff"), "")
        self.assertEqual(self.ok("status", "--short"), "")
        with open(index, "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertFalse(os.path.exists(marker))

    def test_list_without_a_final_newline(self):
        self.write_list("# The clones\n~/src/clone")
        self.assertEqual(
            self.ok("-C", self.clone, "log", "-1", "--format=%s"),
            "Second subject\n")

    def test_bare_repository_as_the_current_directory(self):
        marker = os.path.join(self.tmp, "ran")
        bare = os.path.join(self.tmp, "bare.git")
        git(self.tmp, "clone", "--quiet", "--bare", self.work, bare)
        git(bare, "config", "core.pager", "touch '%s'" % marker)
        res = self.run_read("log", "-1", cwd=bare)
        self.assertEqual(res.returncode, 128, res)
        self.assertEqual(res.stdout, "")
        # A listed clone may be bare.
        self.write_list(bare + "\n")
        self.assertEqual(self.ok("-C", bare, "log", "-1", "--format=%s"),
                         "Second subject\n")
        self.assertFalse(os.path.exists(marker))

    def test_diff_outside_a_working_tree(self):
        # There git diff compares any two files, as with --no-index.
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        for name in ("a", "b"):
            with open(os.path.join(plain, name), "w") as f:
                f.write("TOP-SECRET %s\n" % name)
        self.refused("diff", "a", "b", cwd=plain)
        self.refused("diff", "--", "a", "b", cwd=plain)
        self.refused("diff", "a", "b",
                     cwd=os.path.join(self.work, ".git"))
        bare = os.path.join(self.tmp, "bare.git")
        git(self.tmp, "clone", "--quiet", "--bare", self.work, bare)
        self.write_list(bare + "\n")
        self.refused("-C", bare, "diff", "HEAD", "description")

    def test_a_value_glued_to_its_option_is_not_an_option(self):
        target = os.path.join(self.work, "planted")
        self.assertEqual(self.ok("log", "--format=%s",
                                 "-G--output=" + target), "")
        self.assertEqual(self.ok("log", "--format=%s",
                                 "--grep=--output=" + target), "")
        self.assertFalse(os.path.exists(target))

    def test_diff_no_index(self):
        self.refused("diff", "--no-index", self.secret, "/dev/null",
                     mention="--no-index")
        self.refused("diff", "--no-ind", self.secret, "/dev/null")

    def test_arguments_after_the_separator_are_paths(self):
        target = os.path.join(self.work, "planted")
        self.assertEqual(self.ok("log", "--format=%s", "--", "-weird"), "")
        self.assertEqual(self.ok("diff", "--", "--output=" + target), "")
        self.assertEqual(self.ok("log", "--format=%s", "--",
                                 "--output=" + target), "")
        self.assertFalse(os.path.exists(target))

    def test_a_lone_dash(self):
        for sub in ("log", "show", "diff", "status", "grep", "branch",
                    "tag", "ls-tree", "describe", "cat-file"):
            self.refused(sub, "-")

    def test_diff_of_paths_outside_the_checkout(self):
        # git diff turns to --no-index by itself when given two paths
        # of which one is outside the working tree.
        self.refused("diff", self.secret, "/dev/null")
        self.refused("diff", "--", self.secret, "/dev/null")
        self.refused("diff", "file.txt", "../secret")
        self.refused("diff", "--", "../secret", "file.txt")
        self.refused("diff", "sub/../../secret", "file.txt")
        self.refused("diff", "..", "file.txt")
        self.refused("diff", "file.txt", "..")
        self.refused("diff", "file.txt", "sub/..")
        self.refused("diff", "--", "sub/..", "file.txt")
        self.refused("-C", self.clone, "diff", self.secret, "/dev/null")

    def test_diff_revision_ranges_are_not_paths(self):
        self.assertIn("+VERSION=2", self.ok("diff", "v1..HEAD"))
        self.assertIn("+VERSION=2", self.ok("diff", "v1...HEAD"))
        self.assertEqual(self.ok("diff", "..HEAD"), "")

    def test_grep_pager_and_no_index(self):
        marker = os.path.join(self.work, "ran")
        prog = os.path.join(self.tmp, "prog")
        with open(prog, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(prog, 0o755)
        for opt in (["-O" + prog], ["-O", prog],
                    ["--open-files-in-pager=" + prog],
                    ["--open-files-in-pager"], ["--open-files=" + prog],
                    ["-nO" + prog], ["-lO"]):
            self.refused("grep", *opt, "one")
            self.refused("-C", self.clone, "grep", *opt, "one", "main")
        self.assertFalse(os.path.exists(marker))
        self.refused("grep", "--no-index", "TOP", self.secret)
        self.refused("grep", "--untracked", "one")
        self.refused("grep", "-f", self.secret)
        self.refused("grep", "-f" + self.secret)

    def test_unlisted_directory(self):
        self.refused("-C", self.other, "log", "-1", mention=self.other)
        self.refused("-C", self.work, "status")
        self.refused("-C", self.clone + "/../other", "log", "-1")
        self.refused("-C", os.path.join(self.clone, ".git"), "log", "-1")
        self.refused("-C", "", "log", "-1")
        self.refused("-C", "src/clone", "log", "-1", cwd=self.home)

    def test_list_lines_that_name_no_absolute_path(self):
        self.write_list("src/clone\n#~/src/other\n# ~/src/other\n.\n")
        self.refused("-C", "src/clone", "log", "-1", cwd=self.home)
        self.refused("-C", "#~/src/other", "log", "-1", cwd=self.home)
        self.refused("-C", ".", "log", "-1", cwd=self.clone)
        self.refused("-C", self.other, "log", "-1")

    def test_listed_directory_spellings(self):
        for spelling in (self.clone, self.clone + "/", "~/src/clone"):
            self.assertEqual(
                self.ok("-C", spelling, "log", "-1", "--format=%s"),
                "Second subject\n", spelling)
        self.write_list(self.clone + "/\n")
        self.assertEqual(
            self.ok("-C", "~/src/clone", "log", "-1", "--format=%s"),
            "Second subject\n")

    def test_list_lines_match_whole(self):
        self.write_list("#~/src/other\n~/src/clone ~/src/other\n~/src\n")
        self.refused("-C", self.other, "log", "-1")
        self.refused("-C", self.clone, "log", "-1")

    def test_no_list_file(self):
        os.remove(os.path.join(self.code, "git-clones"))
        self.refused("-C", self.clone, "log", "-1")
        self.assertEqual(self.ok("log", "-1", "--format=%s"),
                         "Second subject\n")

    def test_second_directory_option(self):
        self.refused("-C", self.clone, "-C", self.other, "log", "-1")
        self.refused("-C", self.clone, "-C", "../other", "log", "-1")

    def test_other_subcommands(self):
        for sub in ("commit", "config", "fetch", "add", "push", "worktree",
                    "update-ref", "checkout", "archive", "bundle", "apply",
                    "difftool", "help", "format-patch", "reflog", "stash",
                    "notes", "remote", "gc", "clone", "init", "blame"):
            self.refused(sub, mention=sub)
            self.refused("-C", self.clone, sub)

    def test_git_options_before_the_subcommand(self):
        for opt in (["-c", "core.pager=x"], ["--git-dir=" + self.other],
                    ["--work-tree=/"], ["--exec-path=/"], ["-p"],
                    ["--paginate"], ["--config-env=a=b"],
                    ["--namespace=x"], ["--no-pager"]):
            self.refused(*opt, "log", "-1")
        self.refused()
        self.refused("-C", self.clone)
        self.refused("-C")

    def test_unknown_options_per_subcommand(self):
        for args in (
            ["log", "--ext-diff"], ["show", "--textconv"],
            ["log", "--format"], ["log", "-L1,2:file.txt"],
            ["diff", "--ext-diff"], ["diff", "--output-indicator-new=x"],
            ["diff", "--textconv"], ["log", "--textconv"],
            ["grep", "--textconv", "one"],
            ["status", "--output=x"], ["status", "-z"],
            ["describe", "--dirty"], ["describe", "--broken"],
            ["for-each-ref", "--shell"], ["for-each-ref", "--stdin"],
            ["for-each-ref", "--tcl"], ["for-each-ref", "--perl"],
            ["for-each-ref", "--python"],
            ["rev-parse", "--git-dir"], ["rev-parse", "--parseopt"],
            ["rev-parse", "--sq-quote", "x"],
            ["cat-file", "--batch"], ["cat-file", "--textconv", "x"],
            ["cat-file", "--filters", "x"], ["cat-file", "--batch-check"],
            ["ls-tree", "--format=%(path)"],
            ["tag", "-d", "v1"], ["tag", "-a", "x"], ["tag", "-f", "x"],
            ["tag", "--delete", "v1"], ["tag", "-m", "x", "y"],
            ["tag", "-F", "file.txt", "y"], ["tag", "-e", "y"],
            ["branch", "-d", "main"], ["branch", "-D", "main"],
            ["branch", "-m", "x"], ["branch", "-M", "x"],
            ["branch", "-c", "x"], ["branch", "-f", "x"],
            ["branch", "--edit-description"], ["branch", "-u", "x"],
            ["branch", "--set-upstream-to=x"], ["branch", "--delete", "x"],
            ["merge-base", "--octopus"], ["grep", "--ext-grep"],
            ["grep", "--cached", "one"], ["grep", "--recurse-submodules"],
        ):
            self.refused(*args, mention=args[1])
            self.refused("-C", self.clone, *args)
        self.assertIn("v1", git(self.clone, "for-each-ref"))
        self.assertIn("main", git(self.clone, "for-each-ref"))

    def test_numeric_options_hold_only_digits(self):
        self.assertEqual(self.ok("log", "-1", "--format=%s"),
                         "Second subject\n")
        self.assertEqual(self.ok("log", "-n1", "--format=%s"),
                         "Second subject\n")
        self.assertEqual(self.ok("log", "-n", "1", "--format=%s"),
                         "Second subject\n")
        self.ok("diff", "-U5", "v1")
        self.ok("grep", "-A1", "-B2", "-C3", "one")
        self.refused("log", "-1x")
        self.refused("log", "-1", "-n--output=x")
        self.refused("diff", "-Ux")
        self.refused("grep", "-A1O", "one")
        self.refused("grep", "-1O/bin/true", "one")
        self.refused("grep", "-1x", "one")
        self.refused("log", "-Ux")
        self.refused("show", "-Ux")
        self.refused("log", "-nx")

    def test_git_environment_is_ignored(self):
        other_git = os.path.join(self.other, ".git")
        for env in ({"GIT_DIR": other_git},
                    {"GIT_DIR": other_git, "GIT_WORK_TREE": self.other},
                    {"GIT_CONFIG_COUNT": "1",
                     "GIT_CONFIG_KEY_0": "format.pretty",
                     "GIT_CONFIG_VALUE_0": "format:CONFIGURED"},
                    {"GIT_CONFIG_PARAMETERS": "'format.pretty=format:X'"}):
            with self.subTest(env=sorted(env)):
                control = subprocess.run(
                    ["git", "log", "-1"], cwd=self.work, text=True,
                    capture_output=True, env=dict(GIT_ENV, **env)).stdout
                self.assertNotIn("Second subject", control)
                self.assertIn("Second subject",
                              self.ok("log", "-1", env=env))
                self.assertIn("Second subject",
                              self.ok("-C", self.clone, "log", "-1",
                                      env=env))
        with open(os.path.join(self.work, "file.txt"), "a") as f:
            f.write("three\n")
        env = {"GIT_WORK_TREE": self.other}
        self.assertEqual(self.ok("status", "--short", env=env),
                         " M file.txt\n")
        self.assertIn("+three", self.ok("diff", env=env))

    def test_git_is_found_on_a_fixed_path(self):
        marker = os.path.join(self.tmp, "ran")
        stubs = os.path.join(self.tmp, "stubs")
        os.makedirs(stubs)
        with open(os.path.join(stubs, "git"), "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(os.path.join(stubs, "git"), 0o755)
        env = {"PATH": stubs + os.pathsep + os.environ["PATH"]}
        self.assertEqual(self.ok("log", "-1", "--format=%s", env=env),
                         "Second subject\n")
        self.assertFalse(os.path.exists(marker))

    def test_no_lazy_fetch(self):
        # A partial clone fetches a missing object by itself, with
        # the upload-pack command its configuration names.
        marker = os.path.join(self.tmp, "ran")
        missing = "0123456789abcdef0123456789abcdef01234567"
        for key, value in (
                ("core.repositoryformatversion", "1"),
                ("extensions.partialClone", "origin"),
                ("remote.origin.url", self.clone),
                ("remote.origin.promisor", "true"),
                ("remote.origin.uploadpack", "touch '%s'; false" % marker)):
            git(self.clone, "config", key, value)
        plain_git("-C", self.clone, "cat-file", "-e", missing)
        self.assertTrue(os.path.exists(marker), "git did not lazy-fetch")
        os.unlink(marker)
        for where in (["-C", self.clone], []):
            res = self.run_read(*where, "cat-file", "-e", missing,
                                cwd=self.clone)
            self.assertEqual(res.returncode, 1, res)
            res = self.run_read(*where, "show", missing, cwd=self.clone)
            self.assertEqual(res.returncode, 128, res)
        self.assertFalse(os.path.exists(marker))

    def test_replaced_objects_are_not_read(self):
        blob = git(self.clone, "rev-parse", "v1:file.txt").strip()
        other = git(self.clone, "rev-parse", "main:file.txt").strip()
        git(self.clone, "update-ref", "refs/replace/" + blob, other)
        self.assertEqual(git(self.clone, "show", "v1:file.txt"),
                         "one\nVERSION=2\n")
        self.assertEqual(self.ok("-C", self.clone, "show", "v1:file.txt"),
                         "one\nVERSION=1\n")
        self.assertEqual(self.ok("show", "v1:file.txt", cwd=self.clone),
                         "one\nVERSION=1\n")

    def test_external_diff_and_textconv_do_not_run(self):
        marker = os.path.join(self.tmp, "ran")
        prog = os.path.join(self.tmp, "prog")
        with open(prog, "w") as f:
            f.write("#!/bin/sh\necho \"$0\" >> '%s'\ncat \"$1\"\n"
                    % marker)
        os.chmod(prog, 0o755)
        conv = os.path.join(self.tmp, "conv")
        os.symlink(prog, conv)
        for repo, where in ((self.work, []), (self.clone, ["-C", self.clone])):
            with self.subTest(where=where):
                git(repo, "config", "diff.external", prog)
                git(repo, "config", "diff.conv.textconv", conv)
                with open(os.path.join(repo, ".gitattributes"), "w") as f:
                    f.write("*.txt diff=conv\n")
                with open(os.path.join(repo, "file.txt"), "a") as f:
                    f.write("three\n")
                # Plain git runs the first for diff, the second for
                # log -p and show.
                plain_git("-C", repo, "diff")
                with open(marker) as f:
                    self.assertEqual(f.read(), prog + "\n")
                os.unlink(marker)
                plain_git("-C", repo, "log", "-p", "-1")
                plain_git("-C", repo, "show", "HEAD")
                with open(marker) as f:
                    self.assertEqual(f.read(), (conv + "\n") * 4)
                os.unlink(marker)
                self.assertIn("+three", self.ok(*where, "diff", cwd=repo))
                self.assertIn("+VERSION=2",
                              self.ok(*where, "log", "-p", "-1", cwd=repo))
                self.assertIn("+VERSION=2",
                              self.ok(*where, "show", "HEAD", cwd=repo))
                self.assertFalse(os.path.exists(marker))


class RecipesTest(GitReadCase):
    """The agent copies the recipes, so each must pass the vetting."""

    CLAUDE_MD = os.path.join(HERE, os.pardir, "CLAUDE.md")
    PROMPT = os.path.join(HERE, os.pardir, "scripts",
                          "auto-update-prompt.txt")
    CLONES = os.path.join(HERE, os.pardir, "scripts", "git-clones")
    # The template's package recipes are beside its skeleton; a seeded
    # tracker has them in its own CLAUDE.md. The unfilled slug tells
    # the two apart.
    with open(CLAUDE_MD) as f:
        TEMPLATE = "{{SLUG}}" in f.read()
    DOCS = (CLAUDE_MD, PROMPT) + ((os.path.join(
        HERE, os.pardir, os.pardir, "package",
        "CLAUDE-package-sources.md"),) if TEMPLATE else ())

    HELPER = r"(?:~/src/[^/\s]+/scripts|@HELPERS@)/git-read"
    SUBS = ("branch", "cat-file", "describe", "diff", "for-each-ref",
            "grep", "log", "ls-tree", "merge-base", "rev-parse", "show",
            "status", "tag")

    def text(self, doc):
        with open(doc) as f:
            # A command wrapped with backslashes is one command.
            return re.sub(r"\\\n\s*", "", f.read())

    def commands(self):
        found = []
        for doc in self.DOCS:
            for match in re.finditer(
                    self.HELPER +
                    r"( -C ~/src/\S+)? ([a-z][a-z-]+)((?:(?! \| )[^`\n])*)",
                    self.text(doc)):
                found.append((doc, match.group(0)))
        return found

    def test_documented_commands_are_not_refused(self):
        commands = self.commands()
        subs = set()
        for doc, command in commands:
            words = shlex.split(command)[1:]
            if words[0] == "-C":
                words[1] = self.clone
            subs.add(words[2] if words[0] == "-C" else words[0])
            # What an ellipsis stands for is not here to vet.
            if words[-1] in ("…", "..."):
                del words[-1]
            res = self.run_read(*words)
            self.assertNotEqual(res.returncode, 2, (doc, command, res))
            self.assertNotIn("git-read: ", res.stderr, (doc, command))
        # Every prompt has the two for the worktree, and every
        # CLAUDE.md a recipe that reads a clone.
        self.assertLessEqual({"status", "diff"}, subs)
        self.assertTrue([c for d, c in commands
                         if d == self.CLAUDE_MD and " -C " in c])
        if self.TEMPLATE:
            self.assertGreater(len(commands), 20)
            self.assertLessEqual({"log", "show", "branch"}, subs)

    def test_every_git_read_command_is_one_the_test_runs(self):
        # A command the pattern above does not take in is not vetted:
        # one wrapped without a backslash, the helper by another path,
        # a clone that is not written ~/src/....
        for doc in self.DOCS:
            text = self.text(doc)
            run = set()
            for match in re.finditer(self.HELPER + r"( -C ~/src/\S+)? "
                                     r"[a-z][a-z-]+", text):
                run.add(match.end())
            for match in re.finditer(
                    r"git-read\s+(?:-C\s+(\S+)\s+)?([a-z][a-z-]+)", text):
                if match.group(2) not in self.SUBS \
                        or match.group(1) in ("<clone>", "…"):
                    continue
                self.assertIn(match.end(), run, (doc, match.group(0)))

    def test_every_clone_a_recipe_reads_is_listed(self):
        # git-read refuses a clone scripts/git-clones does not list.
        # The template lists a package tracker's clones commented out.
        with open(self.CLONES) as f:
            lines = f.read().split("\n")
        if self.TEMPLATE:
            lines = [line.lstrip("#") for line in lines]
        for doc, command in self.commands():
            words = shlex.split(command)
            # A placeholder for the clone names none.
            if words[1] == "-C" and "<" not in words[2]:
                self.assertIn(words[2], lines, (doc, command))

    def test_no_recipe_asks_a_remote_for_its_refs(self):
        # git-read does not reach the network, and plain git is
        # denied in the run: a recipe reads refs from a listed clone.
        for doc in self.DOCS:
            self.assertNotIn("ls-remote", self.text(doc), doc)

    def test_no_recipe_calls_git_on_a_clone_directly(self):
        # Plain git is denied in the run. The exceptions are commands
        # for an interactive session, which the prompt never has: a
        # clone's refresh, and the reviewer's diff of the auto-update
        # worktree.
        for doc in self.DOCS:
            with open(doc) as f:
                text = f.read()
            for match in re.finditer(
                    r"(?<![\w/-])git\s+(?:--?[a-z-]+\s+)*-C\s+(\S+)\s+"
                    r"([a-z-]+)", text):
                where, sub = match.group(1), match.group(2)
                self.assertTrue(
                    doc != self.PROMPT
                    and ((sub == "fetch" and where.startswith("~/src/")
                          and not where.startswith("~/src/auto-update/"))
                         or (sub == "diff"
                             and where.startswith("~/src/auto-update/"))),
                    (doc, match.group(0)))


if __name__ == "__main__":
    unittest.main()
