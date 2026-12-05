# Code and architecture review (`cihai/cihai-cli`)

Posture: `experimental` (pre-1.0 command-line front end for the `cihai` CJK
character library).

[Posture](https://github.com/cihai/.github/blob/HEAD/CONTRIBUTING.md#posture)
defines `experimental`, `stable` and `private`.

Review the complete change against `<base>`, including untracked files. Report
all findings in one pass without editing files. Follow
[.github/WRITING.md](.github/WRITING.md) and
[cihai/.github/WRITING.md](https://github.com/cihai/.github/blob/HEAD/WRITING.md).

## Module and ecosystem ownership

| Module / package | Owns | Must not own |
| --- | --- | --- |
| `src/cihai_cli/cli.py` | `argparse` parser construction (`create_parser`), CLI logger setup, `Cihai` initialization/bootstrap trigger, `command_info` and `command_reverse` field filtering (`HUMAN_UNIHAN_FIELDS`, `--all`), YAML output serialization | Direct SQLAlchemy table definitions, raw Unihan archive parsing, or asymmetric flag behavior between `info` and `reverse` |
| `src/cihai_cli/_formatter.py` | `--help` layout and colorized help formatting (`CihaiHelpFormatter`, `HelpTheme`, `create_formatter`) | Query execution, `Cihai` configuration loading, or global environment mutation |
| `src/cihai_cli/_colors.py` | `NO_COLOR` and `FORCE_COLOR` precedence (`Colors`, `ColorMode`, `style`) | Hardcoded TTY assumptions ignoring `NO_COLOR` / `FORCE_COLOR` |
| Upstream `cihai/cihai` and `cihai/unihan-etl` | `Cihai` config expansion, dataset/plugin registration, Unihan database bootstrap (`lookup_char`, `reverse_char`), and raw Unihan ETL (`unihan-etl`) | Cross-package imports of `cihai._internal` or `unihan_etl._internal` inside `cihai_cli` |

### Adapter versus duplicated rule

`cihai_cli` is a thin terminal adapter over `cihai.core.Cihai`: it parses CLI
flags, delegates database bootstrap and character queries to `Cihai`, filters
columns for human display unless `--all` is passed, and formats YAML output.
Block when `cihai_cli` duplicates SQL query filters, config template expansion,
or Unihan table bootstrap logic owned by `cihai` or `unihan_etl`.

### Changing the map

Do not `BLOCK` against `<base>:REVIEW.md`'s prior owner row when a pull request
migrates an invariant cleanly to a single owner, updates callers, tests, and
`REVIEW.md` in the same diff, and states the old and new owner in the pull
request description. Before blocking on placement, state the strongest case
that the change is a valid boundary adapter or ownership transfer and explain
why that case fails.

### Rejected here

- **Duplicating `cihai` query or bootstrap internals in `cli.py`**: Route
  configuration files through `Cihai.from_file`, bootstrap checks through
  `c.unihan.is_bootstrapped` / `c.unihan.bootstrap`, and lookups through
  `c.unihan.lookup_char` and `c.unihan.reverse_char`. Never import
  `cihai._internal` or `unihan_etl._internal`.
- **Asymmetric subcommand behavior or unaligned output changes**
  (`src/cihai_cli/cli.py`): Check both `command_info` and `command_reverse`
  whenever touching field filtering (`HUMAN_UNIHAN_FIELDS` vs `--all`), empty
  result handling, or YAML serialization. Output channel changes (moving from
  `logging` to stdout) must align with
  [#341](https://github.com/cihai/cihai-cli/issues/341) and update
  `docs/index.md` and `tests/test_docs_examples.py` together.
- **Import-time side effects, live network downloads, or mocked library
  owners**: Keep `setup_logger()` inside `cli()` rather than module import, run
  tests against the zipped fixtures in `tests/conftest.py` (`zip_file`,
  `unihan_options`, `tmpdb_file`) instead of mocking `Cihai` or hitting
  `unicode.org`, and assert on `caplog.records` rather than raw `caplog.text`
  substrings where structured records apply.
- **Untested type narrowing or suppressed diagnostics**: Never add bare
  `# type: ignore` or `# noqa`, silent `except Exception: pass` blocks, or
  `TypeGuard` / `TypeIs` helpers without runtime structural checks.

## Regression baseline and decision

1. For bug fixes and behavioral changes, prove the regression test fails on
   `<base>` (or on `<pre_fix_head>` when fixing a defect introduced earlier in
   the same open pull request) through `cli()` against offline `Cihai` fixtures.
2. Run the production-only revert check (for behavioral changes),
   `uv run ruff check .`, `uv run ruff format . --check`, `uv run ty check .`,
   `uv run pytest`, and the shared `check-workarounds` action in CI.
3. Require temporary upstream workarounds to be declared in
   `.github/workarounds.toml` with a pinned issue URL, a
   `pypi:<pkg>>=<version>` removal predicate (or `issue_only = true` with
   `reason_no_lock`), and the workaround `id` cited in source, verified by the
   shared `check-workarounds` action in CI.
4. Emit `BLOCK` or `NO FINDINGS` (plus optional non-blocking `NOTE` items).
   Every `BLOCK` must cite the file and rule or failing input and state a
   concrete test, command, or code observation that would prove the finding
   wrong.

## Verdict

These rules decide which findings block.

- **Base run**: A finding that code misbehaves shows its check run on `<base>`
  and on the change, with one line of output from each.
- **Existing and separate**: Behavior `<base>` already has does not block.
  Report it as a `NOTE`, unless the change adds a promise the behavior breaks;
  then the broken promise is the finding.
- **Unverified**: A gate nobody ran is unverified. Name the command that would
  run it. It holds the merge until someone runs it, and it does not make the
  verdict `BLOCK`.
- **Behavior defects**: A behavior defect blocks when a caller can reach it in
  a supported environment, or when it breaks a promise in the pull request
  description, a docstring, help text or the changelog. Otherwise it is a
  `NOTE`.
- **Checks and claims**: A weakened check, a rule written in a second place and
  a behavior claimed as tested with no test that bites block whether or not a
  caller reaches them.
