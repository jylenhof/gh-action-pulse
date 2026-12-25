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

"""Count GitHub API requests per phase and endpoint, to see where a run spends its time."""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING

from rich.table import Table

from gh_action_pulse.helpers.console import console, format_duration

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    import httpx2

_START_KEY = "gh_action_pulse.request_start"
_DEFAULT_PHASE = "other"

# Endpoint suffixes after /repos/{owner}/{repo}, checked in order.
_ENDPOINTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^$"), "repo"),
    (re.compile(r"^/git/ref/"), "git ref"),
    (re.compile(r"^/commits/"), "commit"),
    (re.compile(r"^/compare/"), "compare"),
    (re.compile(r"^/tags$"), "tags (list)"),
    (re.compile(r"^/branches/"), "branch"),
    (re.compile(r"^/branches$"), "branches (list)"),
    (re.compile(r"^/contents/"), "contents"),
)
_REPO_PATH = re.compile(r"^/repos/[^/]+/[^/]+(?P<rest>/.*)?$")


def classify_endpoint(path: str) -> str:
    """Return a short endpoint label for a GitHub REST API path."""
    if (match := _REPO_PATH.match(path)) is None:
        return path
    rest = match.group("rest") or ""
    for pattern, label in _ENDPOINTS:
        if pattern.search(rest):
            return label
    return rest.split("/")[1]


@dataclass
class EndpointStats:
    """Aggregated numbers for one (phase, endpoint) pair."""

    requests: int = 0
    not_found: int = 0
    errors: int = 0
    seconds: float = 0.0


class RequestStats:
    """Collect GitHub API request statistics through httpx2 event hooks."""

    def __init__(self) -> None:
        """Start with no recorded requests, in the default phase."""
        self._lock = threading.Lock()
        self._phase = _DEFAULT_PHASE
        self.stats: dict[tuple[str, str], EndpointStats] = defaultdict(EndpointStats)
        self.rate_limit_remaining: str | None = None
        self.rate_limit_limit: str | None = None

    @contextmanager
    def phase(self, name: str) -> Generator[None]:
        """Attribute the requests made inside this block to the named phase."""
        previous, self._phase = self._phase, name
        try:
            yield
        finally:
            self._phase = previous

    def event_hooks(self) -> dict[str, list[Callable[..., None]]]:
        """Return the httpx2 event hooks that feed this collector."""
        return {"request": [self._on_request], "response": [self._on_response]}

    @staticmethod
    def _on_request(request: httpx2.Request) -> None:
        request.extensions[_START_KEY] = time.perf_counter()

    def _on_response(self, response: httpx2.Response) -> None:
        started = response.request.extensions.get(_START_KEY)
        elapsed = time.perf_counter() - started if isinstance(started, float) else 0.0
        key = (self._phase, classify_endpoint(response.request.url.path))
        with self._lock:
            entry = self.stats[key]
            entry.requests += 1
            entry.seconds += elapsed
            if response.status_code == HTTPStatus.NOT_FOUND:
                entry.not_found += 1
            elif response.status_code >= HTTPStatus.BAD_REQUEST:
                entry.errors += 1
            self.rate_limit_remaining = response.headers.get("x-ratelimit-remaining", self.rate_limit_remaining)
            self.rate_limit_limit = response.headers.get("x-ratelimit-limit", self.rate_limit_limit)

    @property
    def total_requests(self) -> int:
        """Return the number of requests recorded so far."""
        return sum(entry.requests for entry in self.stats.values())

    def build_table(self) -> Table:
        """Render the statistics as a table, busiest endpoints first within each phase."""
        table = Table(title="GitHub API requests", title_justify="left")
        table.add_column("Phase")
        table.add_column("Endpoint")
        table.add_column("Requests", justify="right")
        table.add_column("404", justify="right")
        table.add_column("Errors", justify="right")
        table.add_column("Time", justify="right")
        table.add_column("Avg", justify="right")
        phase_order = list(dict.fromkeys(phase for phase, _ in self.stats))
        rows = sorted(self.stats.items(), key=lambda item: (phase_order.index(item[0][0]), -item[1].requests))
        for (phase, endpoint), entry in rows:
            table.add_row(
                phase,
                endpoint,
                str(entry.requests),
                str(entry.not_found),
                str(entry.errors),
                format_duration(entry.seconds),
                format_duration(entry.seconds / entry.requests),
            )
        total_seconds = sum(entry.seconds for entry in self.stats.values())
        table.add_section()
        table.add_row(
            "total",
            "",
            str(self.total_requests),
            str(sum(entry.not_found for entry in self.stats.values())),
            str(sum(entry.errors for entry in self.stats.values())),
            format_duration(total_seconds),
            format_duration(total_seconds / self.total_requests) if self.total_requests else "-",
        )
        if self.rate_limit_remaining is not None:
            table.caption = f"Rate limit remaining: {self.rate_limit_remaining}/{self.rate_limit_limit}"
        return table

    def print_report(self) -> None:
        """Print the statistics table when at least one request was made."""
        if self.total_requests:
            console.print(self.build_table())
