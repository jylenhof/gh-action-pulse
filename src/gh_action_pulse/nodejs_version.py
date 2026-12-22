# Copyright (C) 2026  Jean-Yves LENHOF
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Verify that GitHub Actions run on at least a minimum Node.js version.

For every unique action discovered in the project, the check resolves the
manifest at the *recommended* reference (the reference the tool would update the
action to) rather than the currently pinned one, and reports when its Node.js
runtime is below the configured minimum. Composite actions are walked
recursively so that a dependency pulling in an outdated JavaScript action is
also reported.
"""

from __future__ import annotations

import base64
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

import yaml
from githubkit.exception import RequestFailed
from githubkit_schemas.latest.models import ContentFile
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TimeElapsedColumn
from rich.table import Table

from gh_action_pulse.helpers.console import console, format_status_with_ignored, phase_status
from gh_action_pulse.helpers.parallel import iter_completed

if TYPE_CHECKING:
    from collections.abc import Iterable

    from githubkit import GitHub

    from gh_action_pulse.actions import GithubAction

logger = logging.getLogger(__name__)

# ``runs.using`` values such as ``node20`` / ``node24``.
_NODE_USING_RE = re.compile(r"node(\d+)", re.IGNORECASE)
_MANIFEST_FILENAMES = ("action.yml", "action.yaml")
_MIN_OWNER_REPO_SEGMENTS = 2


@dataclass(frozen=True)
class NodeVersionViolation:
    """A resolved action whose Node.js runtime is older than the minimum required."""

    node_version: int
    chain: tuple[str, ...]
    minimum_version: int = 0

    @property
    def action(self) -> str:
        """Return the offending action (the last link of the dependency chain)."""
        return self.chain[-1]

    def format_chain(self) -> str:
        """Return a human readable representation of the dependency chain."""
        return " -> ".join(self.chain)


@dataclass(frozen=True)
class _Location:
    """Where a manifest lives: a remote repository at a ref, or the local work tree."""

    # None means the manifest is read from the local working tree.
    repo_full_name: str | None = None
    ref: str | None = None


class NodeVersionChecker:  # pylint: disable=too-few-public-methods
    """Resolve actions recursively and collect Node.js version violations.

    Exposes a single public entry point (``check_actions``) while keeping the
    recursion state (visited manifests, resolved violations, cached repositories)
    encapsulated in private helpers.
    """

    def __init__(self, g: GitHub, minimum_version: int, repo_root: Path | None = None) -> None:
        """Initialize the checker with a GitHub client and the minimum Node.js version."""
        self._g = g
        self._minimum = minimum_version
        self._root = repo_root if repo_root is not None else Path.cwd()
        self._violations: list[NodeVersionViolation] = []
        self._visited: set[tuple[str | None, str | None, str, int]] = set()
        self._lock = threading.Lock()

    def check_actions(self, actions: Iterable[GithubAction], *, jobs: int = 1) -> list[NodeVersionViolation]:
        """Resolve each action at its recommended reference, ``jobs`` at a time, and return the violations found."""
        action_list = list(actions)
        logger.debug("Checking that recommended actions run on at least Node.js %d...", self._minimum)
        if not action_list:
            return self._violations

        with Progress(
            SpinnerColumn(),
            "[progress.description]{task.description}",
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
            transient=True,
        ) as progress:
            task_id = progress.add_task(f"Checking Node.js >= {self._minimum}", total=len(action_list))
            for action, future in iter_completed(self._check_action, action_list, jobs):
                future.result()
                progress.update(
                    task_id,
                    advance=1,
                    description=f"Checking Node.js >= {self._minimum}  {action.name}",
                )
        # Actions finish in any order: keep the report stable.
        self._violations.sort(key=lambda violation: violation.chain)
        logger.debug(
            "Finished Node.js version check. Found %d action(s) below the minimum.\n",
            len(self._violations),
        )
        return self._violations

    def _check_action(self, action: GithubAction) -> None:
        """Walk one action's manifest at its recommended reference."""
        if action.ignores("nodejs-version"):
            logger.debug("Skipping Node.js version check for action '%s' due to ignore hint.", action.name)
            return
        minimum = action.effective_nodejs_version(self._minimum)
        if minimum <= 0:
            return
        target = self._recommended_target(action)
        if target is not None:
            location, action_dir, display = target
            self._walk(location, action_dir, display, (), minimum)

    @staticmethod
    def _recommended_target(action: GithubAction) -> tuple[_Location, str, str] | None:
        """Build the manifest location for the reference the tool recommends for an action."""
        full_name = action.recommended.repo_canonical_name or action.name
        ref = action.recommended.reference or action.actual.reference
        segments = full_name.split("/")
        if len(segments) < _MIN_OWNER_REPO_SEGMENTS or not ref:
            return None
        repo_full_name = "/".join(segments[:_MIN_OWNER_REPO_SEGMENTS])
        action_dir = "/".join(segments[_MIN_OWNER_REPO_SEGMENTS:])
        label = (
            action.recommended.description
            or action.recommended.reference
            or action.actual.description
            or action.actual.reference
        )
        return _Location(repo_full_name=repo_full_name, ref=ref), action_dir, f"{full_name}@{label}"

    def _resolve(self, target: str, location: _Location, chain: tuple[str, ...], minimum: int) -> None:
        """Resolve a single ``uses:`` reference, recursing into composite actions."""
        resolved = self._resolve_target(target, location)
        if resolved is None:
            return
        child_location, action_dir, display = resolved
        self._walk(child_location, action_dir, display, chain, minimum)

    def _walk(
        self,
        location: _Location,
        action_dir: str,
        display: str,
        chain: tuple[str, ...],
        minimum: int,
    ) -> None:
        """Load a resolved action manifest and process its ``runs`` block, recursing on composites."""
        key = (location.repo_full_name, location.ref, action_dir, minimum)
        with self._lock:
            if key in self._visited:
                return
            self._visited.add(key)

        new_chain = (*chain, display)
        manifest = self._load_manifest(location, action_dir)
        if manifest is None:
            logger.debug("Could not load action manifest for '%s'; skipping.", display)
            return

        runs = manifest.get("runs")
        if isinstance(runs, dict):
            self._process_runs(runs, location, new_chain, minimum)

    def _process_runs(self, runs: dict, location: _Location, chain: tuple[str, ...], minimum: int) -> None:
        """Inspect a manifest ``runs`` block, recording node violations or recursing on composites."""
        using = str(runs.get("using", "")).strip()

        if node_match := _NODE_USING_RE.fullmatch(using):
            version = int(node_match.group(1))
            if version < minimum:
                with self._lock:
                    self._violations.append(
                        NodeVersionViolation(node_version=version, chain=chain, minimum_version=minimum)
                    )
            return

        if using.casefold() != "composite":
            return

        steps = runs.get("steps")
        if isinstance(steps, list):
            for step in steps:
                if isinstance(step, dict) and (step_uses := step.get("uses")):
                    self._resolve(str(step_uses), location, chain, minimum)

    def _resolve_target(
        self,
        target: str,
        location: _Location,
    ) -> tuple[_Location, str, str] | None:
        """Turn a ``uses:`` reference into (manifest location, action directory, display name).

        Returns None for references that carry no Node.js runtime (Docker actions) or that
        cannot be resolved (bare names without a ref that are not local paths).
        """
        if target.startswith("docker://"):
            return None

        if target.startswith(("./", "../")):
            action_dir = str(PurePosixPath(target))
            if action_dir in (".", ""):
                action_dir = ""
            if location.repo_full_name is None:
                display = f"./{action_dir}" if action_dir else "."
            else:
                suffix = f"/{action_dir}" if action_dir else ""
                display = f"{location.repo_full_name}{suffix}@{location.ref}"
            return location, action_dir, display

        if "@" in target:
            path_part, _, ref = target.partition("@")
            segments = path_part.split("/")
            if len(segments) < _MIN_OWNER_REPO_SEGMENTS:
                logger.debug("Skipping unresolvable action reference '%s'.", target)
                return None
            repo_full_name = "/".join(segments[:_MIN_OWNER_REPO_SEGMENTS])
            action_dir = "/".join(segments[_MIN_OWNER_REPO_SEGMENTS:])
            return _Location(repo_full_name=repo_full_name, ref=ref), action_dir, target

        logger.debug("Skipping unresolvable action reference '%s'.", target)
        return None

    def _load_manifest(self, location: _Location, action_dir: str) -> dict | None:
        """Load and parse an ``action.yml``/``action.yaml`` manifest for a given location."""
        for filename in _MANIFEST_FILENAMES:
            path = str(PurePosixPath(action_dir) / filename) if action_dir else filename
            content = self._read_file(location, path)
            if content is None:
                continue
            parsed = self._parse_manifest(content, path)
            if parsed is not None:
                return parsed
        return None

    @staticmethod
    def _parse_manifest(content: str, path: str) -> dict | None:
        """Parse YAML manifest content, returning the mapping or None when unusable."""
        try:
            parsed = yaml.safe_load(content)
        except yaml.YAMLError:
            logger.debug("Failed to parse YAML manifest at '%s'.", path)
            return None
        return parsed if isinstance(parsed, dict) else None

    def _read_file(self, location: _Location, path: str) -> str | None:
        """Read a manifest file either from the local work tree or a remote repository."""
        repo_full_name = location.repo_full_name
        ref = location.ref
        if repo_full_name is None or ref is None:
            file_path = self._root / path
            try:
                return file_path.read_text(encoding="utf-8")
            except OSError, UnicodeDecodeError:
                return None

        try:
            owner, _, repo = repo_full_name.partition("/")
            contents = self._g.rest.repos.get_content(owner, repo, path, ref=ref).parsed_data
        except RequestFailed:
            return None
        if isinstance(contents, list) or not isinstance(contents, ContentFile) or contents.encoding != "base64":
            # A directory, symlink or submodule was returned instead of a file.
            return None
        try:
            return base64.b64decode(contents.content).decode("utf-8")
        except UnicodeDecodeError, ValueError:
            return None


def report_node_version_violations(
    violations: Iterable[NodeVersionViolation],
    minimum_version: int,
    *,
    ignored_count: int = 0,
    elapsed: float | None = None,
) -> None:
    """Log and display each action running below the required Node.js version."""
    violation_list = list(violations)
    label = f"Checking Node.js >= {minimum_version}…"
    if not violation_list:
        phase_status(label, format_status_with_ignored("OK", ignored_count), elapsed=elapsed)
        return

    phase_status(
        label,
        format_status_with_ignored(f"{len(violation_list)} violation(s)", ignored_count),
        style="red",
        elapsed=elapsed,
    )

    table = Table(title=f"Node.js < {minimum_version}", show_header=True, header_style="red")
    table.add_column("Action")
    table.add_column("Node")
    table.add_column("Chain")
    for violation in violation_list:
        table.add_row(violation.action, str(violation.node_version), violation.format_chain())
        logger.error(
            "Action '%s' runs on Node.js %d which is below the required minimum of %d (dependency chain: %s).",
            violation.action,
            violation.node_version,
            violation.minimum_version or minimum_version,
            violation.format_chain(),
        )
    console.print(table)
