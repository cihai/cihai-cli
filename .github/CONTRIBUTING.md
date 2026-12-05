# Contributing

Thanks for looking. Bug reports with a reproduction — the character or term
you looked up, the command, and what came back — are the most useful
contribution right now. cihai-cli's output currently travels over `logging`
rather than a dedicated stdout channel (see
[WRITING.md](WRITING.md#cli-help-text-and-error-messages)); giving it a
stable, scriptable contract is tracked in
[#341](https://github.com/cihai/cihai-cli/issues/341) and is a good place to
start a design discussion before writing code.

How this project writes prose — README, `CHANGES`, release notes, commit
messages, CLI help text, logging, docstrings, and source comments — is set
out separately in [WRITING.md](WRITING.md). Read that before changing any of
it. The constraints every change is held to, and the map of what is where,
are in [AGENTS.md](../AGENTS.md); architectural ownership and review criteria
are in [REVIEW.md](../REVIEW.md).

## Getting set up

```console
$ uv sync --all-extras --dev
```

This installs the `dev` dependency group: `cihai` and `PyYAML` (runtime),
`pytest` plus `pytest-rerunfailures`, `pytest-mock`, and `pytest-watcher`
(testing), `ruff` and `ty` plus type stubs (lint), `coverage` and
`pytest-cov` (coverage), and the `gp-sphinx` documentation stack (docs).

## The gates

Format:

```console
$ uv run ruff format .
```

Lint:

```console
$ uv run ruff check . --fix --show-fixes
```

Type-check:

```console
$ uv run ty check .
```

Test:

```console
$ uv run pytest
```

Documentation is a gate, not a courtesy. Examples in docstrings and under
`src/cihai_cli/` and `docs/` are executed by `pytest`; the doctest flags live
in `pyproject.toml`, so there is no separate doctest step and a green
`pytest` is the proof. `README.md` is not part of that mechanism — see
[WRITING.md](WRITING.md#documented-examples-that-run). `docs/index.md` carries
a second, independent check: `tests/test_docs_examples.py` runs the literal
`cihai` commands shown there and compares the output.

CI runs Ruff, ty, and the test suite with coverage on Python 3.15. It
type-checks the project twice, once at the minimum supported Python
version and once at the matrix version.

Check declared upstream workarounds in `.github/workarounds.toml` against
`uv.lock`.

CI runs the shared
[check-workarounds](https://github.com/libtmux/.github/tree/main/actions/check-workarounds)
action for this. To run it locally, set `CHECK_WORKAROUNDS` to
`actions/check-workarounds/check_workarounds.py` in a checkout of
`libtmux/.github`:

```console
$ python3 -B "${CHECK_WORKAROUNDS:?path to check_workarounds.py}" --root .
```

Before claiming a test or a gate works, show it failing. A gate that has
never been red is an assumption. Fix a regression rather than disabling or
skipping its test.

### Imports and typing

- Standard library: namespace imports (`import pathlib`, not `from pathlib
  import Path`). Third-party packages may use `from x import Y`.
- Typing: `import typing as t`, access via `t.NamedTuple`, `t.Iterator`, and
  so on.
- Every file starts with `from __future__ import annotations` — `ruff`'s
  `isort` config (`required-imports`) enforces it.
- `ty check .` checks the package, tests, root fixtures, Sphinx configuration,
  and documentation extensions. Its default target is the minimum Python
  version in `requires-python`. Ruff requires parameter and return annotations.

## Tests

The suite never downloads the live UNIHAN dataset. `tests/conftest.py`
builds a `Unihan.zip` from `tests/fixtures` for each test that needs one
(`zip_file`, `zip_path`, `unihan_options`), and points a fresh SQLite
database at `tmpdb_file`. Use those fixtures, plus `tmp_path` and
`monkeypatch`, rather than hand-rolled temp files or `unittest.mock` — prefer
real `cihai`/`unihan_etl` integration through the fixtures over mocking the
library.

`addopts` in `pyproject.toml` sets `--reruns=0`, so `pytest-rerunfailures` is
installed but inert by default; a flaky test is a bug, not a candidate for a
rerun flag.

Assert on log output through `caplog.records`, not `caplog.text` string
matching — see the testing-logs guidance in
[WRITING.md's Logging section](WRITING.md#logging).

Watch mode: `uv run ptw .` (`just start` runs the suite once, then watches).
`just watch-test` uses `entr(1)` instead, when installed.

### Verifying test bite

For bug fixes and behavioral changes, show that the regression test fails
inside the real owner call once modified non-test production files are back at
`origin/master` (or `<pre_fix_head>` when fixing a defect introduced earlier in
the same pull request) and newly added production files are gone:

```console
$ : "${BITE_TEST:?set BITE_TEST to the regression test}" && \
  wt=$(mktemp -d) && \
  git worktree add --quiet --detach "$wt" HEAD && \
  ( cd "$wt" && \
    base=${BITE_BASE:-origin/master} && \
    git diff --name-only --no-renames "$base" HEAD | \
    grep -E '\.py$' | \
    grep -Ev '(^|/)tests?/|(^|/)conftest\.py$|(^|/)test_[^/]*\.py$|_test\.py$' \
      > bite.files && \
    git restore --source="$base" --worktree \
      --pathspec-from-file=bite.files && \
    { uv run pytest -rf "$BITE_TEST" 2>&1 | tee bite.log; \
      grep -E '^FAILED ' bite.log | \
        grep -F -- "$BITE_TEST" | \
        grep -Ev 'ImportError|ModuleNotFoundError'; } ); \
  bite=$?; \
  git worktree remove --force "$wt"; \
  test "$bite" -eq 0
```

This runs in a disposable `git worktree` at `HEAD`, so the checkout and any
uncommitted edit stay untouched; commit the change first. Set `BITE_TEST` to a
pytest node id such as `tests/test_x.py::test_name`. `BITE_BASE` defaults to
`origin/master`; set it to the pre-fix commit when the defect was introduced
earlier in the same pull request. The command succeeds only when the runner
reports that test as failed, and it prints the failure line. A missing runner,
a build error or an import error prints no such line, so it is not a bite.
Check that the printed failure is the assertion that describes the defect.

## Documentation

```console
$ just build-docs
```

builds the Sphinx site (Furo-based, via `gp-sphinx`) to `docs/_build/html`.
`just start-docs` runs `sphinx-autobuild` with livereload; `just design-docs`
additionally watches static assets for CSS/JS work.

Nothing under `docs/` is generated output to avoid hand-editing, with one
exception: `docs/cli/*.md` and `docs/api.md` wrap `.. argparse::` and
`.. automodule::` directives, so the command reference itself comes from
`src/cihai_cli/cli.py` at build time — edit the source, not the rendered
argument tables (see
[Reference pages](WRITING.md#reference-pages)). A `{ref}` that does not
resolve fails the build; build the docs before committing a documentation
change.

## Releasing

Never create tags. Never push tags. The owner handles tagging and tag pushes,
because a tag triggers the publish workflow. See
[Release commits](WRITING.md#release-commits).

Releases publish to PyPI via OIDC trusted publishing, triggered by a
`v<version>` git tag:

1. Update `CHANGES` with the release notes.
2. Bump the version in `src/cihai_cli/__about__.py`.
3. Commit as `Tag v<version>` and push.
4. The release owner creates and pushes the `v<version>` tag.
5. CI (`.github/workflows/tests.yml`, the `release` job) builds and publishes
   to PyPI automatically.

## Pull requests

One subject per pull request. Unrelated cleanup found along the way belongs
in its own commit, and usually in its own pull request.

Discuss a substantial change via an issue before making it.

Update the documentation when a change affects the public interface — the
CLI's flags or output, configuration keys, or an exported Python symbol.

Commit format is in [WRITING.md](WRITING.md#commits). You may merge once you
have sign-off from one other developer; without merge permission, ask a
maintainer to merge for you.

## Decorum

- Participants will be tolerant of opposing views.
- Participants must ensure that their language and actions are free of personal
  attacks and disparaging personal remarks.
- When interpreting the words and actions of others, participants should always
  assume good intentions.
- Behaviour which can be reasonably considered harassment will not be tolerated.

Based on [Ruby's Community Conduct Guideline](https://www.ruby-lang.org/en/conduct/).

## Security

Please do not open a public issue for a vulnerability. Report it through
GitHub's private vulnerability reporting on this repository's Security tab
(`https://github.com/cihai/cihai-cli/security/advisories/new`), which is
enabled for this repository.
