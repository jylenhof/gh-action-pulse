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

"""Test helpers that expose a PyGithub-shaped mock repository through a githubkit-shaped client."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import httpx2
from githubkit.exception import RequestFailed
from githubkit.response import Response


def github_exception(status: int, *_args: object) -> RequestFailed:
    """Build a githubkit RequestFailed carrying the given HTTP status (extra args are ignored)."""
    request = httpx2.Request("GET", "https://api.github.com/test")
    return RequestFailed(Response(httpx2.Response(status, request=request), Any))


def _parsed(value: Any) -> SimpleNamespace:  # noqa: ANN401
    return SimpleNamespace(parsed_data=value)


def make_client(repo: MagicMock, *, owner: str = "actions", name: str = "checkout") -> MagicMock:
    """Return a githubkit-like client whose endpoints delegate to a PyGithub-shaped mock repository."""
    client = MagicMock()
    client.rest.repos.get.side_effect = lambda *_a, **_k: _parsed(repo)
    client.rest.git.get_ref.side_effect = lambda _o, _r, ref: _parsed(
        SimpleNamespace(object_=repo.get_git_ref(ref).object)
    )
    client.rest.repos.get_commit.side_effect = lambda _o, _r, ref: _parsed(repo.get_commit(sha=ref))
    client.rest.repos.get_branch.side_effect = lambda _o, _r, branch: _parsed(repo.get_branch(branch))
    client.rest.repos.compare_commits.side_effect = lambda _o, _r, basehead: _parsed(
        repo.compare(*basehead.split("..."))
    )

    def paginate(endpoint: Any, **_kwargs: Any) -> Any:  # noqa: ANN401
        return {
            client.rest.repos.list_tags: repo.get_tags,
            client.rest.repos.list_branches: repo.get_branches,
        }[endpoint]()

    client.paginate.side_effect = paginate
    client.owner, client.name = owner, name
    return client


def attach_repo(action: Any, repo: MagicMock) -> None:  # noqa: ANN401
    """Wire a GithubAction to a mock repository the way get_fully_qualified would."""
    action.repo = repo
    action._g = make_client(repo)
    action._owner, _, action._repo_name = action.name.partition("/")
