# Model release

One commit holding `CHANGES`, `pyproject.toml`, `src/<package>/__about__.py` and
`uv.lock`. The example releases cihai-cli 0.36.0.

## Changelog

Date the section, write its lead, and open the next one above it. Keep the
placeholder comments exactly as the file has them.

```markdown
## cihai-cli 0.37.x (unreleased)

<!-- KEEP THIS PLACEHOLDER - DO NOT REMOVE OR MODIFY THIS LINE -->
_Notes on the upcoming release will go here._
<!-- END PLACEHOLDER - ADD NEW CHANGELOG ENTRIES BELOW THIS LINE -->

## cihai-cli 0.36.0 (2026-12-26)

cihai-cli 0.36.0 moves to cihai 0.39.0, so `cihai info --all` shows `kCihaiT`
again and the character data fields match Unicode 17.0. Before upgrading, note
that Python 3.11 is the new minimum, and delete an existing cihai database so it
is rebuilt with the missing values.

### Breaking changes
```

## Commit

```text
Tag v0.36.0

why: Ship cihai 0.39.0 and unihan-etl 0.44.0 to CLI users, so
`cihai info --all` shows kCihaiT again.

what:
- Date the 0.36.0 CHANGES section (2026-12-26) and add its lead
  paragraph
- Open a fresh 0.37.x unreleased placeholder
- Bump version 0.35.0 -> 0.36.0 in pyproject.toml, __about__.py,
  and uv.lock
```

## What to copy

- The lead starts with the project and version, says what users get, and ends
  with what to check before upgrading. Two to four sentences.
- The subject is `Tag v<version>` and nothing else. The reason goes in the body.
- The commit changes no code. A fix found while releasing gets its own commit
  first.
