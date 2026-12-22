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

"""Defines the UniqGithubActions collection for deduplicated action references."""

import logging
import time
from typing import TYPE_CHECKING

from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TimeElapsedColumn

from gh_action_pulse.actions import GithubAction, GithubActionNotFoundError, GithubActionReferenceNotFoundError
from gh_action_pulse.helpers.console import console, phase_status
from gh_action_pulse.helpers.constants import DEFAULT_JOBS
from gh_action_pulse.helpers.parallel import iter_completed
from gh_action_pulse.helpers.uses_line import USES_LINE_PATTERN, parse_trailing_comments

logger = logging.getLogger(__name__)


if TYPE_CHECKING:
    from pathlib import Path

    from githubkit import GitHub


class GithubActionReferencesNotFoundError(Exception):
    """Exception raised after the lookup when one or more uses-line references do not exist upstream."""

    def __init__(self, errors: list[GithubActionReferenceNotFoundError]) -> None:
        """Initialize with every reference lookup failure found during the run."""
        self.errors = sorted(errors, key=lambda item: (item.name, item.reference))
        super().__init__("\n".join(str(error) for error in self.errors))


class UniqGithubActions:
    """A collection of unique GitHub Actions harvested from project files."""

    def __init__(self) -> None:
        """Initialize an empty set of GitHub Actions."""
        self._actions: set[GithubAction] = set()

    def init_from_full_list(self, full_list: dict[Path, list[dict[int, str]]]) -> None:
        """Parse action references from a scanned list of file matches."""
        logger.debug("Parsing action references from scanned files with de-duplication...")
        for matches in full_list.values():
            for match_dict in matches:
                for line in match_dict.values():
                    if match := USES_LINE_PATTERN.search(line):
                        name: str = match.group("name")
                        reference: str = match.group("reference")
                        actual_description, actual_comments = parse_trailing_comments(match.group("comments"))
                        logger.debug(
                            "Found action \n=>name: %s \n=>reference: %s \n=>actual description: %s"
                            " \n=>actual_comments: %s",
                            name,
                            reference,
                            actual_description,
                            actual_comments,
                        )
                        action = GithubAction(
                            name=name,
                            reference=reference,
                            actual_description=actual_description,
                            comments=actual_comments,
                        )
                        self.add(action)
        logger.debug("Finished parsing action references. Total unique actions found: %d\n", len(self._actions))

    def add(self, action: GithubAction) -> None:
        """Add a unique GithubAction to the collection."""
        self._actions.add(action)

    def get_actions(self) -> set[GithubAction]:
        """Return the set of collected GitHub Actions."""
        return self._actions

    def __getitem__(self, index: int) -> GithubAction:
        """Allow indexing into the set of actions."""
        return list(self._actions)[index]

    def get_item(
        self,
        name: str,
        reference: str,
        description: str | None,
        comments: list[str] | None = None,
    ) -> GithubAction:
        """Look up a GithubAction by name, reference, description, and optional comments."""
        for i in self._actions:
            if (
                i.name == name
                and i.actual.reference == reference
                and i.actual.description == description
                and (comments is None or i.actual.comments == comments)
            ):
                return i
        raise GithubActionNotFoundError

    def get_fully_qualified(self, g: GitHub, min_age: int, *, jobs: int = DEFAULT_JOBS) -> set[GithubAction]:
        """Update all actions in the collection with metadata from the GitHub API, ``jobs`` at a time."""
        actions = list(self.get_actions())
        if not actions:
            return set()

        qualified: set[GithubAction] = set()
        not_found: list[GithubActionReferenceNotFoundError] = []
        started = time.perf_counter()
        with Progress(
            SpinnerColumn(),
            "[progress.description]{task.description}",
            BarColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            console=console,
            transient=True,
        ) as progress:
            task_id = progress.add_task("Looking up upstream action metadata", total=len(actions))
            for action, future in iter_completed(lambda action: action.get_fully_qualified(g, min_age), actions, jobs):
                try:
                    qualified.add(future.result())
                except GithubActionReferenceNotFoundError as exc:
                    not_found.append(exc)
                progress.update(task_id, advance=1, description=f"Looking up upstream action metadata  {action.name}")
        if not_found:
            # Lookups finish in any order: keep the report stable.
            not_found.sort(key=lambda exc: (exc.name, exc.reference))
            raise GithubActionReferencesNotFoundError(not_found)
        phase_status(
            "Looking up upstream action metadata…",
            "OK",
            elapsed=time.perf_counter() - started,
        )
        return qualified

    def get_stale_actions(self, max_age: int) -> list[GithubAction]:
        """Return actions whose min_age eligible tag is older than max_age."""
        stale: list[GithubAction] = []
        for action in self.get_actions():
            effective_max_age = action.effective_max_age(max_age)
            if effective_max_age <= 0:
                if action.ignores("max-age"):
                    logger.debug("Skipping max-age check for action '%s' due to ignore hint.", action.name)
                continue
            if not action.is_tag_fresh(effective_max_age):
                stale.append(action)
        return stale
