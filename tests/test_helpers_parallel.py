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

"""Tests for the thread-pool helper used to look actions up concurrently."""

import contextvars
import threading

import pytest

from gh_action_pulse.helpers.parallel import iter_completed

_CLIENT: contextvars.ContextVar[str | None] = contextvars.ContextVar("client", default=None)


def test_every_item_is_yielded_with_its_result() -> None:
    """Each item comes back paired with the future of its own call."""
    results = {item: future.result() for item, future in iter_completed(lambda n: n * 2, range(10), 4)}

    assert results == {n: n * 2 for n in range(10)}


def test_calls_run_concurrently() -> None:
    """With enough workers, the calls overlap (a barrier would time out if they ran one by one)."""
    barrier = threading.Barrier(3, timeout=5)

    def wait(_item: int) -> int:
        return barrier.wait()

    assert len(list(iter_completed(wait, range(3), 3))) == 3


def test_caller_context_is_visible_to_workers() -> None:
    """Context variables set by the caller (such as the open GitHub client) reach the worker threads."""
    token = _CLIENT.set("open-client")
    try:
        seen = {future.result() for _item, future in iter_completed(lambda _n: _CLIENT.get(), range(4), 2)}
    finally:
        _CLIENT.reset(token)

    assert seen == {"open-client"}


def test_errors_are_raised_by_the_future() -> None:
    """A failing call does not stop the others; its error surfaces when its result is read."""

    def fail_on_two(n: int) -> int:
        if n == 2:
            raise ValueError(n)
        return n

    outcomes = dict(iter_completed(fail_on_two, range(4), 2))

    with pytest.raises(ValueError, match="2"):
        outcomes[2].result()
    assert outcomes[3].result() == 3


def test_leaving_early_cancels_pending_calls() -> None:
    """Breaking out of the loop does not run the calls that have not started yet."""
    started: list[int] = []
    lock = threading.Lock()

    def record(n: int) -> int:
        with lock:
            started.append(n)
        return n

    for _item, _future in iter_completed(record, range(50), 1):
        break

    assert len(started) < 50
