# Model bump

Two commits: the dependency, then the changelog. The example moves cihai-cli
from cihai 0.38.0 to 0.39.0.

## Commit 1: the dependency

`pyproject.toml` and `uv.lock` only.

```text
py(deps) cihai 0.39.0, unihan-etl 0.44.0

why: Track latest cihai/unihan-etl, released in lockstep.

what:
- Bump cihai floor ~=0.38.0 -> ~=0.39.0
- Relock: cihai 0.38.0 -> 0.39.0, unihan-etl 0.43.0 -> 0.44.0
  (cihai 0.39.0 pins unihan-etl~=0.44.0, so the floor bump
  is what pulls in unihan-etl 0.44.0)

See also:
- https://cihai.git-pull.com/history.html
- https://unihan-etl.git-pull.com/history.html
```

cihai and unihan-db depend on unihan-etl alone, so theirs reads
`py(deps) Bump unihan-etl v0.43.0 -> v0.44.0`.

## Commit 2: the changelog

`CHANGES` only, once the pull request has a number.

```text
docs(CHANGES) cihai 0.39.0, unihan-etl 0.44.0
```

```markdown
### Dependencies

#### Minimum `cihai~=0.39.0` (was `~=0.38.0`) (#NN)

This brings `unihan-etl` 0.44.0, whose fields match Unicode 17.0.
`cihai info --all` shows `kCihaiT` again. If you already have a cihai database,
delete it so the next command rebuilds it.
```

## Pull request

Title: the first commit's subject. Keep the headings and prompts of
`.github/PULL_REQUEST_TEMPLATE.md`; the baseline and failure prompts are
`N/A, dependency bump`.

```markdown
Closes: N/A, dependency bump

## Summary

- Bump cihai from 0.38.0 to 0.39.0, which brings unihan-etl 0.44.0 and its Unicode 17.0 fields.
- Show `kCihaiT` again in `cihai info --all`, once an existing database is rebuilt.

No cihai-cli code changes were needed.

See cihai CHANGES: https://cihai.git-pull.com/history/#cihai-0-39-0-2026-12-26
```

## What to copy

- The commit says which limit moved and why the second package moved with it.
- The changelog says what users will notice and what they must do, in a few
  lines. A bump they will not notice needs one sentence.
- The summary comes from running both versions, not from the upstream notes.
- Tick only the checks that ran.
