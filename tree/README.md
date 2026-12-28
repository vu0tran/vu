# tree

Git worktrees that are ready at once and take next to no space. For any git repository, whatever it is written in; no
set-up, no file in the project needed. One program, written in [Vu](https://github.com/vu0tran/vu).

```
$ tree new fix-login
/Users/me/app-fix-login: ready in 0.29 s (branch fix-login, at 1a2b3c4 Sort the menu)
  brought along: node_modules, target, .next
  not brought, may hold secrets: .env
    (--secrets brings them, or a line "bring PATH" in .treeconfig)
```

`git worktree add` gives you the sources, written once more, and nothing else: the packages have to be installed again
and everything built again, and all of it takes its full space again, in every folder. `tree new` clones the folder you
are in, with what was installed and built there. On APFS (macOS) and on btrfs and XFS (Linux) a clone shares its
blocks with the original until one of the two changes a block, so the new folder costs only its files' names and
times: about 0.3 KB a file on APFS. Times are kept, so the first build does what differs and no more.

    tree new NAME [--from BRANCH] [--like FOLDER] [--at PATH] [--detach] [--secrets]
    tree list [--size] [--md]
    tree done NAME [--yes] [--unmerged] [--drop PATH]
    tree slim NAME... | --all [--equal] [--built] [--yes]
    tree ready [--off]

`tree new` writes the new folder's path to standard output and all else to standard error: `cd "$(tree new x)"`.

## What comes along

- **Tracked files** as the commit has them. Unsaved changes in the source folder stay there, always.
- **Ignored files** (node_modules, target, build, .venv ...) as clones.
- **Not** files that git neither knows nor ignores: they are somebody's unsaved work. They are named in the output, a
  whole folder of them once: nothing in it is looked at, however large it is.
- **Not** what may hold secrets (.env, *.pem, *.key, credentials.json ...), unless you say `--secrets`. Keys inside
  installed packages are test data and do come along, unless they lie right in the top folder (target/.env is yours).
  This goes by names: a secret in a file called data.json is not
  recognized.
- **Not** other worktrees inside the folder, nor checkouts of other repositories that point elsewhere: used from a
  second place, git would change the first one's index. Submodules stay empty, as with `git worktree add`.
- **Not** files that were being written at that moment. A build that runs in the source while it is cloned could leave
  half a file with a time that says it is finished; without it, it is made again.

## Folders that know where they are

Some tools write the whole path of the folder into what they make. A cloned CMake folder left as it is builds *in the
original*, and says that all is well. So:

| made by | what happens |
|---|---|
| CMake, configure, ninja | the paths in its text files are rewritten, times kept |
| Python's venv | the paths in bin/, *.pth, direct_url.json and pyvenv.cfg are rewritten |
| Meson | left out: it keeps paths in a file of its own format |
| Cargo, npm, pnpm, Go | nothing to do |
| links with a whole path into the source | lead into the new folder, if their target came along |

If the old or the new path has a space or another special character, the first two are left out as well. For others there
is `paths PATH` in the file below. A tool of another kind that stores whole paths is not noticed.

## .treeconfig (not needed)

    leave PATH     don't bring it
    bring PATH     bring it, though it lies in something left out or looks like a secret
    share PATH     no clone but a link to the source's own: huge data that is only read
    paths PATH     its texts name the source folder: rewrite them for the new one
    output PATH    made by builds: tree done and tree slim may remove it

The nearest line above a path decides.

## Very many files

Cloning takes time for each file: 100,000 files took 1.9 to 3.2 s on a busy Mac. So from 20,000 files on, `tree new`
starts one process that makes a clone for the next one, beside the main folder (`.NAME-ready`), at low priority, and
ends. The next `tree new` moves that into place and clones only what has changed in the source since: 0.3 to 0.5 s for
the same 100,000. Nothing runs in between.

- The very first `tree new`, and one given before the next clone is there, take the full time.
- One is kept, of the folder that was cloned last.
- The price: the names and times once more, and the old contents of whatever the source has replaced since.
- None is made while less than 10 GB of the disk are free.
- `tree ready` makes one at once, also for fewer files. `tree ready --off` removes it and none is ever made again
  (until the next `tree ready`).

## Ending a worktree

`tree done NAME` says what would go; `--yes` does it. It refuses, and says why, while there are

- unsaved changes, also those hidden by assume-unchanged or skip-worktree, or a merge or rebase under way,
- files git was never told of,
- ignored files that look like somebody's work: new or changed since the folder was made, outside of folders only
  tools write (or, in build/, dist/ and the like, with a name such as plan.md), and different from the source's,
- commits that are in no other branch, on no remote and under no tag (`--unmerged`: the folder goes, the branch stays),
- a process that works in it, runs a program of it or has a file of it open (your own; others can't be seen),
- worktrees, submodules or repositories of their own inside, or a lock.

The folder is first renamed, then looked at a second time, then removed. No branch is ever deleted. The numbers of all
commits the folder was ever at are kept in `.git/tree-done/`, so one that was amended or reset away can still be found
while git keeps it (two weeks by default).

`tree slim` wins space without that: files of the same bytes come to share their blocks (compared byte by byte; name,
rights and time stay; never in a folder where a process works), and what builds made in *finished* folders can go.

## Limits

- A file system that can't share blocks (ext4, HFS+, another disk than the source's): the sources are written by git as
  ever and the rest is left out, or copied whole with `--copy`.
- The clone isn't one moment in time. If an install runs in the source meanwhile, wait for it.
- git 2.36 or later. The hook post-checkout isn't run. Windows isn't supported.
- On Linux files are cloned one at a time, so the first `tree new` is slower than on a Mac: 100,000 files took 1.8 to 4.3 s on
  btrfs and 2.4 to 12 s on XFS (disk images on CI machines). With a prepared clone it is 0.1 to 0.3 s on both. Tried on Ubuntu
  24.04 only, by the tests in CI (btrfs, XFS, ext4); nobody has worked with it there yet.

## Building and testing

    vu build tree.vu -o tree
    tests/test.py ./tree           # tests/test.py ./tree --big: also 100,000 files and full disks

`disk.c` is the little C that Vu's library doesn't cover; `tree.vu` reads the command line, `make.vu` is `tree new`,
`body.vu` what a folder is filled with, `ready.vu` the prepared clone, `index.vu` git's index, `rules.vu` what comes
along, `finished.vu` and `slim.vu` the two ways to end, `overview.vu` the list, `repo.vu` git's worktrees.
