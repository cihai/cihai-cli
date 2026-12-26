"""Show the next step in the cihai release chain, and check a finished release.

Reads PyPI, GitHub and the docs sites. Nothing here writes to a checkout,
pushes, tags or publishes.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import tomllib
import typing as t
import urllib.error
import urllib.request

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

if t.TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

INDEX_TRIES = 10
INDEX_WAIT = 6
COMMAND_LIMIT = 120
# Blank lines, comments and the "notes will go here" line of a changelog.
PLACEHOLDER = re.compile(r"\s*|<!--.*|_.*_")
# The docs sites answer 403 to urllib's default User-Agent.
HEADERS = {"Cache-Control": "no-cache", "User-Agent": "release-chain/1.0"}


class DriverError(Exception):
    """A request the driver cannot satisfy, reported as one line."""


@dataclasses.dataclass(frozen=True)
class Project:
    """One package of the chain and how to try it once installed."""

    name: str
    upstream: str | None
    smoke: tuple[str, ...]
    expect: str


PROJECTS = {
    project.name: project
    for project in (
        Project(
            "unihan-etl",
            None,
            ("unihan-etl", "export", "-f", "kDefinition", "-F", "csv"),
            "Saved output to",
        ),
        Project(
            "cihai",
            "unihan-etl",
            (
                "python",
                "-c",
                (
                    "from cihai.core import Cihai; c = Cihai(); c.unihan.bootstrap(); "
                    "print(c.unihan.lookup_char('好').first().kDefinition)"
                ),
            ),
            "good",
        ),
        Project("cihai-cli", "cihai", ("cihai", "info", "好"), "good"),
        Project(
            "unihan-db",
            "unihan-etl",
            ("python", "-c", "from unihan_db import bootstrap; print('imported')"),
            "imported",
        ),
    )
}


@dataclasses.dataclass(frozen=True)
class State:
    """What PyPI and the default branch say about one project."""

    project: Project
    published: Version
    published_needs: SpecifierSet
    master: Version
    master_needs: SpecifierSet
    unreleased: list[str] = dataclasses.field(default_factory=list)
    tests: str = "unknown"


def fetch(url: str) -> str:
    """Return the body of a public page, skipping caches where they allow it."""
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return str(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = f"{url} returned {e.code}"
        raise DriverError(msg) from e
    except (urllib.error.URLError, TimeoutError) as e:
        msg = f"could not reach {url}"
        raise DriverError(msg) from e


def run(
    command: Sequence[str],
    cwd: pathlib.Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a command, reporting a missing or stuck tool as one line."""
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            cwd=cwd,
            env=env,
            timeout=COMMAND_LIMIT,
        )
    except FileNotFoundError as e:
        msg = f"{command[0]} is not installed"
        raise DriverError(msg) from e
    except subprocess.TimeoutExpired as e:
        msg = f"{' '.join(command[:3])} ran past {COMMAND_LIMIT} seconds"
        raise DriverError(msg) from e


def gh(*args: str) -> str:
    """Return the output of a read-only ``gh`` command."""
    done = run(["gh", *args])
    if done.returncode:
        reason = done.stderr.strip() or f"exit {done.returncode}"
        msg = f"gh {' '.join(args[:2])}: {reason.splitlines()[0]}"
        raise DriverError(msg)
    return done.stdout


def gh_file(name: str, path: str, ref: str = "master") -> str:
    """Return one file of a project's repository at a branch or tag."""
    return gh(
        "api",
        f"repos/cihai/{name}/contents/{path}?ref={ref}",
        "-H",
        "Accept: application/vnd.github.raw",
    )


def needs(requirements: list[str], upstream: str | None) -> SpecifierSet:
    """Return the versions of ``upstream`` that a requirement list accepts."""
    if upstream is None:
        return SpecifierSet()
    for requirement in map(Requirement, requirements):
        if canonicalize_name(requirement.name) == upstream:
            return requirement.specifier
    msg = f"found no {upstream} requirement in {requirements}"
    raise DriverError(msg)


def unreleased_notes(changes: str) -> list[str]:
    """Return the entry titles of a changelog's unreleased section.

    Notes without a title are listed by their first line, or one per bullet.
    """
    notes: list[str] = []
    inside = titled = started = False
    for line in changes.splitlines():
        if line.startswith("#"):
            if line.startswith("## "):
                inside = line.endswith("(unreleased)")
            titled = inside and line.startswith("#### ")
            started = False
            if titled:
                notes.append(line.removeprefix("#### "))
        elif not inside or titled or PLACEHOLDER.fullmatch(line):
            continue
        elif line.startswith("- ") or not started:
            notes.append(f"(no title) {line.removeprefix('- ')}")
            started = True
    return notes


def read_state(project: Project) -> State:
    """Gather one project's published and default-branch state."""
    info = json.loads(fetch(f"https://pypi.org/pypi/{project.name}/json"))["info"]
    meta = tomllib.loads(gh_file(project.name, "pyproject.toml"))["project"]
    runs = json.loads(
        gh(
            "run",
            "list",
            f"--repo=cihai/{project.name}",
            "--branch=master",
            "--workflow=tests.yml",
            "--limit=1",
            "--json=status,conclusion",
        )
    )
    return State(
        project=project,
        published=Version(info["version"]),
        published_needs=needs(info["requires_dist"] or [], project.upstream),
        master=Version(meta["version"]),
        master_needs=needs(meta["dependencies"], project.upstream),
        unreleased=unreleased_notes(gh_file(project.name, "CHANGES")),
        tests=(runs[0]["conclusion"] or runs[0]["status"]) if runs else "none",
    )


def next_step(state: State, upstream: State | None, upstream_busy: bool) -> str | None:
    """Return the step a project needs, or None when it is up to date."""
    if state.master > state.published:
        return f"tag: master is at {state.master}, which is not on PyPI"
    if upstream is None:
        return None
    if upstream_busy:
        return f"wait: {upstream.project.name} has a step to finish first"
    if upstream.published not in state.master_needs:
        return (
            f"bump: move {upstream.project.name}{state.master_needs} "
            f"to ~={upstream.published}"
        )
    if upstream.published not in state.published_needs:
        return (
            f"release: master accepts {upstream.project.name} {upstream.published}, "
            f"but {state.published} on PyPI does not"
        )
    return None


def plan(states: dict[str, State]) -> dict[str, str | None]:
    """Work out every project's step, upstream first."""
    steps: dict[str, str | None] = {}
    for name, state in states.items():
        upstream = state.project.upstream
        steps[name] = next_step(
            state,
            states[upstream] if upstream else None,
            bool(upstream and steps[upstream]),
        )
    return steps


def command_status() -> int:
    """Print each project's position in the chain and its next step."""
    with concurrent.futures.ThreadPoolExecutor() as pool:
        states = {s.project.name: s for s in pool.map(read_state, PROJECTS.values())}
    steps = plan(states)
    for name, state in states.items():
        upstream = state.project.upstream
        pin = f"  needs {upstream}{state.master_needs}" if upstream else ""
        print(f"{name}  PyPI {state.published}  tests {state.tests}{pin}")
        print(f"  next: {steps[name] or 'nothing'}")
        for note in state.unreleased:
            print(f"  unreleased: {note}")
    return 0


def check_tag(project: Project, version: str) -> str:
    """Check the tag is on master and its files carry the version."""
    meta = tomllib.loads(gh_file(project.name, "pyproject.toml", f"v{version}"))
    if meta["project"]["version"] != version:
        msg = f"v{version} holds version {meta['project']['version']}"
        raise DriverError(msg)
    where = f"repos/cihai/{project.name}/compare/v{version}...master"
    position = gh("api", where, "--jq", ".status").strip()
    if position not in {"ahead", "identical"}:
        msg = f"v{version} is not on master ({position})"
        raise DriverError(msg)
    return f"v{version} is on master"


def check_pypi(project: Project, version: str) -> str:
    """Check PyPI holds a wheel and an sdist that are not yanked."""
    page = json.loads(fetch(f"https://pypi.org/pypi/{project.name}/{version}/json"))
    kinds = {file["packagetype"] for file in page["urls"] if not file["yanked"]}
    if kinds != {"bdist_wheel", "sdist"}:
        msg = f"PyPI offers {sorted(kinds) or 'no files'}"
        raise DriverError(msg)
    return "PyPI has the wheel and the sdist"


def install(requirement: str, env: dict[str, str]) -> None:
    """Install a release, waiting while PyPI's caches catch up with it.

    PyPI caches its index per format and compression, so only uv can tell when
    uv sees the release.
    """
    for _ in range(INDEX_TRIES):
        done = run(
            ("uv", "pip", "install", "--quiet", "--refresh", requirement), env=env
        )
        if not done.returncode:
            return
        reason = " ".join(done.stderr.split())
        if f"no version of {requirement} " not in reason:
            msg = f"uv pip install failed: {reason[-300:]}"
            raise DriverError(msg)
        time.sleep(INDEX_WAIT)
    msg = f"uv does not see {requirement} on PyPI yet"
    raise DriverError(msg)


def check_install(project: Project, version: str) -> str:
    """Install the release as a user would and run it on real data."""
    fetch(f"https://pypi.org/pypi/{project.name}/{version}/json")
    with tempfile.TemporaryDirectory(prefix="release-chain-") as directory:
        home = pathlib.Path(directory)
        env = {
            **{k: v for k, v in os.environ.items() if k != "UV_EXCLUDE_NEWER"},
            "UV_NO_CONFIG": "1",
            "VIRTUAL_ENV": str(home / "venv"),
            "PATH": f"{home / 'venv' / 'bin'}{os.pathsep}{os.environ['PATH']}",
        }
        # Only the release runs without the user's data; uv keeps its cache.
        clean = env | {
            f"XDG_{kind}_HOME": str(home / kind.lower())
            for kind in ("CACHE", "CONFIG", "DATA")
        }
        # uv runs where the caller is, since a version manager may pin it there.
        done = run(("uv", "venv", "--quiet", str(home / "venv")), env=env)
        if done.returncode:
            msg = f"uv venv failed: {done.stderr.strip()[-300:]}"
            raise DriverError(msg)
        install(f"{project.name}=={version}", env)
        done = run(project.smoke, cwd=home, env=clean)
        output = done.stdout + done.stderr
        if done.returncode:
            msg = f"{' '.join(project.smoke[:3])} failed: {output.strip()[-300:]}"
            raise DriverError(msg)
        if project.expect not in output:
            msg = f"{project.smoke[0]} did not print {project.expect!r}"
            raise DriverError(msg)
    return "a fresh install runs"


def check_docs(project: Project, version: str) -> str:
    """Check the public changelog page shows the release."""
    url = f"https://{project.name}.git-pull.com/history/"
    if f"{project.name} {version} (" not in fetch(url):
        msg = f"{url} does not show {version}"
        raise DriverError(msg)
    return "the changelog page shows the release"


def command_verify(name: str, version: str) -> int:
    """Check one release everywhere a user meets it."""
    checks: tuple[Callable[[Project, str], str], ...] = (
        check_tag,
        check_pypi,
        check_install,
        check_docs,
    )

    def results() -> Iterator[tuple[bool, str]]:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            for future in [
                pool.submit(check, PROJECTS[name], version) for check in checks
            ]:
                try:
                    yield True, future.result()
                except DriverError as e:
                    yield False, str(e)

    failed = 0
    for passed, message in results():
        print(f"{'ok  ' if passed else 'FAIL'}  {message}")
        failed += not passed
    return 1 if failed else 0


def main() -> int:
    """Run one command."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="show each project's next step")
    verify = commands.add_parser("verify", help="check a finished release")
    verify.add_argument("project", choices=PROJECTS)
    verify.add_argument("version")
    args = parser.parse_args()
    try:
        if args.command == "status":
            return command_status()
        return command_verify(args.project, args.version.removeprefix("v"))
    except DriverError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
