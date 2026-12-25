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

"""Tests for the GitHub API request statistics collector."""

from unittest.mock import MagicMock, patch

import httpx2
import pytest

from gh_action_pulse.helpers.request_stats import RequestStats, classify_endpoint
from gh_action_pulse.main import create_github_client


@pytest.mark.parametrize(
    ("path", "label"),
    [
        ("/repos/actions/checkout", "repo"),
        ("/repos/actions/checkout/git/ref/tags/v4", "git ref"),
        ("/repos/actions/checkout/commits/abc", "commit"),
        ("/repos/actions/checkout/compare/a...b", "compare"),
        ("/repos/actions/checkout/tags", "tags (list)"),
        ("/repos/actions/checkout/branches/main", "branch"),
        ("/repos/actions/checkout/branches", "branches (list)"),
        ("/repos/actions/checkout/contents/action.yml", "contents"),
        ("/repos/actions/checkout/releases/latest", "releases"),
        ("/rate_limit", "/rate_limit"),
    ],
)
def test_classify_endpoint(path: str, label: str) -> None:
    """REST paths are grouped by endpoint, without owner, repo or ref."""
    assert classify_endpoint(path) == label


def _exchange(stats: RequestStats, path: str, status: int, headers: dict[str, str] | None = None) -> None:
    request = httpx2.Request("GET", f"https://api.github.com{path}")
    for hook in stats.event_hooks()["request"]:
        hook(request)
    response = httpx2.Response(status, request=request, headers=headers)
    for hook in stats.event_hooks()["response"]:
        hook(response)


def test_requests_are_counted_per_phase_and_endpoint() -> None:
    """Each response is attributed to the active phase, with 404s and errors counted apart."""
    stats = RequestStats()
    with stats.phase("metadata"):
        _exchange(stats, "/repos/a/b", 200)
        _exchange(stats, "/repos/a/b/git/ref/heads/x", 404)
        _exchange(stats, "/repos/a/b/git/ref/tags/x", 200)
    with stats.phase("nodejs"):
        _exchange(
            stats, "/repos/a/b/contents/action.yml", 500, {"x-ratelimit-remaining": "41", "x-ratelimit-limit": "50"}
        )
    _exchange(stats, "/rate_limit", 200)

    assert stats.total_requests == 5
    assert stats.stats["metadata", "git ref"].requests == 2
    assert stats.stats["metadata", "git ref"].not_found == 1
    assert stats.stats["nodejs", "contents"].errors == 1
    assert stats.stats["other", "/rate_limit"].requests == 1
    assert stats.rate_limit_remaining == "41"
    assert stats.rate_limit_limit == "50"


def test_print_report_renders_a_table() -> None:
    """The report lists every endpoint, a total row and the remaining rate limit."""
    stats = RequestStats()
    with stats.phase("metadata"):
        _exchange(stats, "/repos/a/b/tags", 200, {"x-ratelimit-remaining": "9", "x-ratelimit-limit": "10"})

    with patch("gh_action_pulse.helpers.request_stats.console") as mock_console:
        stats.print_report()

    table = mock_console.print.call_args.args[0]
    assert table.row_count == 2
    assert table.caption == "Rate limit remaining: 9/10"


def test_print_report_is_silent_without_requests() -> None:
    """Nothing is printed when the run made no API request."""
    with patch("gh_action_pulse.helpers.request_stats.console") as mock_console:
        RequestStats().print_report()

    mock_console.print.assert_not_called()


@pytest.mark.parametrize(("debug", "registered"), [(True, True), (False, False)])
def test_create_github_client_reports_only_in_debug(*, debug: bool, registered: bool) -> None:
    """The statistics table is scheduled for the end of the run only at DEBUG level."""
    ctx = MagicMock()
    with patch("gh_action_pulse.main.logger") as mock_logger:
        mock_logger.isEnabledFor.return_value = debug
        _client, stats = create_github_client(ctx, "token")

    assert isinstance(stats, RequestStats)
    assert ctx.call_on_close.called is registered
