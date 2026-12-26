---
name: release-chain
description: Use when releasing cihai or cihai-cli, rolling a new unihan-etl or cihai release out to the packages that depend on it, asking what order to release them in, or checking that a release reached PyPI and the docs.
---

# Release the cihai chain

`unihan-etl` → `cihai` → `cihai-cli`. Each must be on PyPI before the next can
use it. `unihan-db` also follows `unihan-etl`, and nothing here depends on it.

`chain.py`, next to this file, works out the next step and checks finished
releases. It never writes to a checkout, pushes or tags.

Needs `uv`, `git` and a logged-in `gh`. Commands run from the root of cihai-cli.

## Publish only what the user asked for

Pushing a `v*` tag publishes to PyPI, and a published version cannot be
replaced. In every repository the owner decides on tags.

- Merge a pull request, push a release commit or push a tag only when the user
  asked for that release in this conversation.
- Otherwise stop with the step prepared and tested, and ask.
- Never force-push `master`, and never move or delete a tag.

## Find the next step

```console
$ uv run --frozen python .agents/skills/release-chain/chain.py status
```

Do the step it names, then run it again. Finish when every project you were
asked to release says `next: nothing`.

- `bump`: the project's limit excludes the newest upstream release.
- `release`: `master` accepts it, but the version on PyPI does not.
- `tag`: the release commit is on `master` and not published.
- `wait`: something upstream comes first.

`unreleased` lines never block the chain. Tell the user about them; releasing
them is their choice.

## Bump: one pull request

1. Work in a fresh clone or worktree of `origin/master`, on a branch named
   `<upstream>-v<version>`.
2. Raise the limit in `pyproject.toml` and lock only what moved:

   ```console
   $ UV_EXCLUDE_NEWER="3 days" uv lock --upgrade-package cihai --upgrade-package unihan-etl
   ```

3. Run the gates in `.github/CONTRIBUTING.md`. Fix what the new upstream breaks
   in its own commit.
4. Run the same commands with the published release and with the branch, each on
   its own empty data directory. The difference is what the changelog says.
5. Commit the dependency, open the pull request, then commit the changelog entry
   with its number. Copy the shape of [bump.md](references/bump.md).
6. Merge once CI passes, with a merge commit titled `<PR title> (#NN)`.

## Release: one commit on `master`, then a tag

Release commits go straight to `master`, not through a pull request.

1. Start from a clean `master`, level with GitHub, with passing tests.
2. Set the version in `pyproject.toml` and `src/<package>/__about__.py`, refresh
   `uv.lock`, and date the changelog section. Copy the shape of
   [release.md](references/release.md).
3. Run the gates, then build the wheel, install it in an empty environment and
   run it on real data.
4. Commit, push, and wait for the tests on that commit.
5. Create an annotated tag on that commit and push only the tag:

   ```console
   $ git tag -a v0.36.0 -m v0.36.0
   ```

   ```console
   $ git push origin refs/tags/v0.36.0
   ```

6. Wait for the tag's `release` job, then verify.

## Verify a release

```console
$ uv run --frozen python .agents/skills/release-chain/chain.py verify cihai-cli 0.36.0
```

It checks the tag, PyPI, a fresh install run on real data, and the public
changelog page. Any `FAIL` exits 1. Do not start the next project until the
install passes.

## Gotchas

- **`~=0.44.0` accepts 0.44.1 but not 0.45.0.** An upstream patch release needs
  no bump. A minor one needs a bump and a release at every step below it.
- **`uv lock` can rewrite the lockfile's settings** on a machine whose uv
  settings differ from the maintainer's. Keep `UV_EXCLUDE_NEWER`, and check
  `exclude-newer-span` survives in the diff.
- **PyPI shows a release before installers can see it.** `verify` waits up to a
  minute for the install index.
- **Unreleased notes drift.** Tool versions and action versions named there may
  have moved since. Check them against `pyproject.toml` and the workflows before
  dating the section.
- **Text without a heading in the unreleased section** ends up reading as the
  release's lead. File it under a heading first.
- **`gh` loses its login when `XDG_CONFIG_HOME` is changed.** Set the `XDG_*`
  variables only for the command being tried.
- **A cihai database outlives an upgrade.** A new field stays empty until the
  user deletes the database, so say so in the changelog.

## Troubleshooting

- **`verify` says the changelog page does not show the release:** compare the
  page's `last-modified` with the docs run on `master`. An older date means
  CloudFront is serving a cached copy, not that the build failed.
- **`uv` finds no version of the new upstream:** it is inside uv's cooldown. The
  project needs `<upstream> = false` under `[tool.uv.exclude-newer-package]`.
