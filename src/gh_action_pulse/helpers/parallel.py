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

"""Run independent per-action work concurrently on a small thread pool."""

from __future__ import annotations

import contextvars
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterable


def iter_completed[T, R](func: Callable[[T], R], items: Iterable[T], jobs: int) -> Generator[tuple[T, Future[R]]]:
    """Run ``func`` on every item with up to ``jobs`` threads and yield (item, future) as each one finishes.

    Each call runs in a copy of the caller's context, so context-bound state such as the GitHub client
    opened for the run is shared with the worker threads. Leaving the loop early (an exception or a break)
    cancels the calls that have not started yet.
    """
    with ThreadPoolExecutor(max_workers=max(1, jobs), thread_name_prefix="gh-action-pulse") as executor:
        futures = {executor.submit(contextvars.copy_context().run, func, item): item for item in items}
        try:
            for future in as_completed(futures):
                yield futures[future], future
        finally:
            executor.shutdown(wait=True, cancel_futures=True)
