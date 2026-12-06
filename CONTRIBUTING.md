<!--
SPDX-License-Identifier: MIT OR Apache-2.0
Copyright (c) 2026 Pawel Pajor
-->

# Contributing to dots-scripts

What DOTS is, and how it changes, is decided in
[dots-stream](https://github.com/PawelPajor/dots-stream); reading and
writing streams belongs in
[dots-codec](https://github.com/PawelPajor/dots-codec).

## 1. Proposing a change

1. Beyond a small fix, open an issue first.
2. Make the change on a branch, one change per branch.
3. Keep the tests of every script passing.
4. Open a pull request. The maintainer accepts or declines it, giving
   the reason.

## 2. Adding a script

A script is a top-level directory, named after what it does, with its
own dependencies, tests, README and CI workflow
(`.github/workflows/<directory>.yml`).

## 3. Licence headers

Every file starts with an SPDX header, as the existing files show.
Files that cannot carry one are listed in `REUSE.toml`. CI checks this
with [REUSE](https://reuse.software).

## 4. Commit messages

Commit messages follow
[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/),
with the subject in the imperative mood. The scope is the script
directory, and the type sets the version of that script:

| Type   | Use            | Version |
|--------|----------------|---------|
| `feat` | New capability | `minor` |
| `fix`  | Correction     | `patch` |

Other types of commits don't change the version.

A breaking change is marked with `!` after the type and raises
`major`, or `minor` while `major` is 0.

## 5. Licence of contributions

Unless you explicitly state otherwise, any contribution you
intentionally submit for inclusion in this repository, as defined in
the Apache-2.0 licence, is dual-licensed under `MIT OR Apache-2.0`,
without any additional terms or conditions.
