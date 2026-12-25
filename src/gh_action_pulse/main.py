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

"""This script scans GitHub Actions workflow and action definition files for 'uses:' statements."""

import datetime as dt
import logging
import re
import time
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from githubkit import GitHub
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from gh_action_pulse import __version__
from gh_action_pulse.actions import GithubAction, GithubActionArchivedError, GithubActionReferenceNotFoundError
from gh_action_pulse.full_list_of_existing_actions import FullListOfExistingActions
from gh_action_pulse.helpers.console import console, error, format_status_with_ignored, phase_status
from gh_action_pulse.helpers.constants import (
    ALLOWED_IGNORE_CHECKS,
    ALLOWED_OVERRIDE_KEYS,
    ARCHIVED_ACTION_ERROR_EXIT_CODE,
    DEFAULT_JOBS,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_AGE,
    DEFAULT_MINIMUM_NODEJS_VERSION,
    GITHUB_TOKEN_ERROR_EXIT_CODE,
    INVALID_REFERENCE_ERROR_EXIT_CODE,
    MAX_JOBS,
    MAX_MIN_AGE,
    NODEJS_VERSION_ERROR_EXIT_CODE,
    SEARCH_CONFIGS,
    STALE_TAG_ERROR_EXIT_CODE,
)
from gh_action_pulse.helpers.github import get_github_token
from gh_action_pulse.helpers.request_stats import RequestStats
from gh_action_pulse.helpers.uses_line import USES_LINE_PATTERN, parse_trailing_comments
from gh_action_pulse.nodejs_version import (
    NodeVersionChecker,
    NodeVersionViolation,
    report_node_version_violations,
)
from gh_action_pulse.uniq_actions import GithubActionReferencesNotFoundError, UniqGithubActions

logger = logging.getLogger(__name__)
app = typer.Typer()


@dataclass(frozen=True)
class Replacement:
    """A single uses-line rewrite proposed or applied by the tool."""

    file: Path
    line_number: int
    old: str
    new: str


@dataclass
class UpdateResult:
    """Outcome of applying (or dry-running) recommended action updates."""

    files_changed: int = 0
    replacements: list[Replacement] = field(default_factory=list)


@dataclass(frozen=True)
class IgnoredCheck:
    """A per-action check skipped because of an inline ignore hint."""

    action: str
    check: str
    detail: str


@dataclass(frozen=True)
class OverriddenSetting:
    """A per-action threshold taken from an inline override hint."""

    action: str
    check: str
    detail: str


def version_callback(*, value: bool) -> None:
    """Print the package version and exit when --version is passed."""
    if value:
        typer.echo(__version__)
        raise typer.Exit


def validate_min_age(min_age: int) -> int:
    """Validate that min_age is within the allowed range."""
    if min_age < 0:
        msg_min: str = "min_age must be 0 or greater."
        raise ValueError(msg_min)
    if min_age > MAX_MIN_AGE:
        msg_max: str = f"min_age cannot exceed {MAX_MIN_AGE} days."
        raise ValueError(msg_max)
    return min_age


def validate_min_age_cli(min_age: int) -> int:
    """Typer callback that validates min_age using shared business logic."""
    try:
        return validate_min_age(min_age)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def validate_max_age(max_age: int) -> int:
    """Validate that max_age is within the allowed range."""
    if max_age < 0:
        msg: str = "max_age must be 0 or greater."
        raise ValueError(msg)
    return max_age


def validate_max_age_cli(max_age: int) -> int:
    """Typer callback that validates max_age using shared business logic."""
    try:
        return validate_max_age(max_age)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def validate_minimum_nodejs_version(minimum_nodejs_version: int) -> int:
    """Validate that the minimum Node.js version is 0 or greater (0 disables the check)."""
    if minimum_nodejs_version < 0:
        msg: str = "minimum_nodejs_version must be 0 or greater."
        raise ValueError(msg)
    return minimum_nodejs_version


def validate_minimum_nodejs_version_cli(minimum_nodejs_version: int) -> int:
    """Typer callback that validates minimum_nodejs_version using shared business logic."""
    try:
        return validate_minimum_nodejs_version(minimum_nodejs_version)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


class LogLevel(StrEnum):
    """Logging levels supported by the CLI."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


def configure_logging(log_level: LogLevel) -> None:
    """Configure logging with RichHandler for diagnostic output on stderr."""
    logging.basicConfig(
        level=getattr(logging, log_level),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(
                console=console,
                show_path=False,
                rich_tracebacks=True,
                markup=False,
            )
        ],
        force=True,
    )
    # httpx2 logs every request at INFO: only show that traffic when debugging.
    logging.getLogger("httpx2").setLevel(logging.DEBUG if log_level == LogLevel.DEBUG else logging.WARNING)


def create_github_client(ctx: typer.Context, token: str) -> tuple[GitHub, RequestStats]:
    """Build the GitHub client for the whole run, counting its requests and reporting them in a DEBUG run."""
    request_stats = RequestStats()
    if logger.isEnabledFor(logging.DEBUG):
        ctx.call_on_close(request_stats.print_report)
    g = GitHub(token, event_hooks=request_stats.event_hooks())
    # Keep one HTTP client (connection pool and HTTP cache) open for the whole run instead of one per request.
    ctx.with_resource(g)
    return g, request_stats


def check_node_versions(
    g: GitHub,
    uniq_github_actions: UniqGithubActions,
    minimum_nodejs_version: int,
    *,
    jobs: int = 1,
) -> list[NodeVersionViolation]:
    """Run the recursive Node.js version check on recommended references and report violations."""
    actions = uniq_github_actions.get_actions()
    if minimum_nodejs_version <= 0 and not any(
        not action.ignores("nodejs-version") and (value := action.override("nodejs-version")) is not None and value > 0
        for action in actions
    ):
        return []
    checker = NodeVersionChecker(g, minimum_nodejs_version)
    started = time.perf_counter()
    ignored_count = sum(1 for action in actions if action.ignores("nodejs-version"))
    violations = checker.check_actions(actions, jobs=jobs)
    report_node_version_violations(
        violations,
        minimum_nodejs_version,
        ignored_count=ignored_count,
        elapsed=time.perf_counter() - started,
    )
    return violations


def _format_uses_change(old_line: str, new_line: str) -> str:
    """Build a compact old → new display for a rewritten uses line."""
    old_match = re.search(r"uses:\s*(.+)$", old_line.strip())
    new_match = re.search(r"uses:\s*(.+)$", new_line.strip())
    old_ref = old_match.group(1) if old_match else old_line.strip()
    new_ref = new_match.group(1) if new_match else new_line.strip()
    return f"{old_ref} → {new_ref}"


def apply_recommended_updates(
    results: dict[Path, list[dict[int, str]]],
    uniq_github_actions: UniqGithubActions,
    *,
    dry_run: bool,
) -> UpdateResult:
    """Rewrite scanned files with recommended action references (unless in dry-run mode)."""
    result = UpdateResult()
    started = time.perf_counter()
    for file, actions_list in results.items():
        logger.debug("Reading %s file to update github actions", file)
        with Path.open(file) as f:
            file_lines = f.readlines()  # start with index 0
        logger.debug("%s file read to update github actions\n", file)
        file_changed = False
        for action_with_line in actions_list:
            for line_number, full_line in action_with_line.items():
                if match := USES_LINE_PATTERN.search(full_line):
                    name: str = match.group("name")
                    actual_reference: str = match.group("reference")
                    actual_description, actual_comments = parse_trailing_comments(match.group("comments"))
                    uniq_action = uniq_github_actions.get_item(
                        name, actual_reference, actual_description, actual_comments
                    )
                    if replacement := uniq_action.get_updated_uses_replacement(
                        actual_reference=actual_reference,
                        actual_comments=actual_comments,
                    ):
                        old_line = file_lines[line_number - 1]
                        logger.debug("Changing line number: %s", line_number)
                        logger.debug("from:\n%s", old_line)
                        file_lines[line_number - 1] = re.sub(
                            pattern=(
                                r"^(?P<prefix>\s*[-]?\s{0,1}uses:\s*)"
                                r"(?:[^@\s]+)@[^\s#]+(?:\s+#\s+.+)?"
                            ),
                            repl=r"\g<prefix>" + replacement,
                            string=file_lines[line_number - 1],
                        )
                        new_line = file_lines[line_number - 1]
                        logger.debug("to:\n%s", new_line)
                        result.replacements.append(
                            Replacement(
                                file=file,
                                line_number=line_number,
                                old=old_line.rstrip("\n"),
                                new=new_line.rstrip("\n"),
                            )
                        )
                        file_changed = True
        if file_changed:
            result.files_changed += 1
            if dry_run:
                logger.debug("Dry Run Mode! So Would have normally update github actions in %s file", file)
            else:
                logger.debug("Writing these changes to update github actions in %s file", file)
                with Path.open(file, mode="wt") as f:
                    f.writelines(file_lines)
                logger.debug("End of writing %s file to update github actions\n", file)

    _print_updates_table(result, dry_run=dry_run, elapsed=time.perf_counter() - started)
    return result


def _print_updates_table(result: UpdateResult, *, dry_run: bool, elapsed: float | None = None) -> None:
    """Render a Rich table of proposed or applied uses-line rewrites."""
    if not result.replacements:
        phase_status("Applying updates…", "No changes needed", elapsed=elapsed)
        return

    count = len(result.replacements)
    status = f"{count} proposed" if dry_run else f"{count} applied"
    style = "yellow" if dry_run else "cyan"
    phase_status("Applying updates…", status, style=style, elapsed=elapsed)

    title = "Updates (dry-run)" if dry_run else "Updates"
    table = Table(title=title, show_header=True, header_style=style)
    table.add_column("File")
    table.add_column("Line", justify="right")
    table.add_column("Change")
    for replacement in result.replacements:
        table.add_row(
            str(replacement.file),
            str(replacement.line_number),
            Text(_format_uses_change(replacement.old, replacement.new)),
        )
    console.print(Panel(table, border_style=style))


def collect_ignored_checks(
    actions: list[GithubAction],
    *,
    max_age_enabled: bool,
    min_age_enabled: bool,
    nodejs_enabled: bool,
) -> list[IgnoredCheck]:
    """Build the recap of skipped checks and unknown ignore ids."""
    ignored: list[IgnoredCheck] = []
    allowed = ", ".join(sorted(ALLOWED_IGNORE_CHECKS))
    for action in sorted(actions, key=lambda item: (item.name, item.actual.reference)):
        if max_age_enabled and action.ignores("max-age"):
            ignored.append(IgnoredCheck(action.name, "max-age", "hint on uses: line"))
        if min_age_enabled and action.ignores("min-age"):
            ignored.append(IgnoredCheck(action.name, "min-age", "hint on uses: line"))
        if nodejs_enabled and action.ignores("nodejs-version"):
            ignored.append(IgnoredCheck(action.name, "nodejs-version", "hint on uses: line"))
        for unknown in sorted(action.actual.ignore_hint.unknown):
            ignored.append(IgnoredCheck(action.name, unknown, f"unknown check id (allowed: {allowed})"))
            logger.warning(
                "Unknown ignore check '%s' on action '%s'; allowed values are: %s.",
                unknown,
                action.name,
                allowed,
            )
    return ignored


def collect_overridden_settings(
    actions: list[GithubAction],
    *,
    min_age: int,
    max_age: int,
    minimum_nodejs_version: int,
) -> list[OverriddenSetting]:
    """Build the recap of applied override hints and invalid assignments."""
    overridden: list[OverriddenSetting] = []
    allowed = ", ".join(sorted(ALLOWED_OVERRIDE_KEYS))
    defaults = {"max-age": max_age, "min-age": min_age, "nodejs-version": minimum_nodejs_version}
    for action in sorted(actions, key=lambda item: (item.name, item.actual.reference)):
        hint = action.actual.override_hint
        for check in ("max-age", "min-age", "nodejs-version"):
            if (value := hint.values.get(check)) is None or action.ignores(check):
                continue
            if check == "nodejs-version":
                detail = f"{value} (CLI: {defaults[check]})"
            else:
                detail = f"{value} days (CLI: {defaults[check]})"
            overridden.append(OverriddenSetting(action.name, check, detail))
        for unknown in sorted(hint.unknown):
            overridden.append(OverriddenSetting(action.name, unknown, f"unknown override key (allowed: {allowed})"))
            logger.warning(
                "Unknown override key '%s' on action '%s'; allowed values are: %s.",
                unknown,
                action.name,
                allowed,
            )
        for raw_key, reason in hint.invalid:
            overridden.append(OverriddenSetting(action.name, raw_key, reason))
            logger.warning(
                "Invalid override '%s' on action '%s': %s",
                raw_key,
                action.name,
                reason,
            )
    return overridden


def report_ignored_checks(ignored_checks: list[IgnoredCheck]) -> None:
    """Display checks skipped because of inline ignore hints."""
    ignored_list = list(ignored_checks)
    if not ignored_list:
        return

    table = Table(title="Ignored checks", show_header=True, header_style="cyan")
    table.add_column("Action")
    table.add_column("Check")
    table.add_column("Detail")
    for item in ignored_list:
        table.add_row(item.action, Text(item.check), item.detail)
    console.print(table)


def report_overridden_settings(overridden_settings: list[OverriddenSetting]) -> None:
    """Display per-line threshold overrides from inline hints."""
    if not overridden_settings:
        return

    table = Table(title="Overridden settings", show_header=True, header_style="cyan")
    table.add_column("Action")
    table.add_column("Setting")
    table.add_column("Detail")
    for item in overridden_settings:
        table.add_row(item.action, Text(item.check), item.detail)
    console.print(table)


def find_uses_locations(results: dict[Path, list[dict[int, str]]], name: str, reference: str) -> list[str]:
    """Return the `file:line` locations of every uses-line pointing at name@reference."""
    locations: list[str] = []
    for file, matches in results.items():
        for match_dict in matches:
            for line_number, line in match_dict.items():
                match = USES_LINE_PATTERN.search(line)
                if match and match.group("name") == name and match.group("reference") == reference:
                    locations.append(f"{file}:{line_number}")
    return locations


def report_invalid_references(
    errors: list[GithubActionReferenceNotFoundError],
    results: dict[Path, list[dict[int, str]]],
) -> None:
    """Display every uses-line reference that does not exist upstream, with its locations."""
    table = Table(title="Invalid references", show_header=True, header_style="red")
    table.add_column("Action")
    table.add_column("Reference")
    table.add_column("Used in")
    for exc in errors:
        locations = find_uses_locations(results, exc.name, exc.reference)
        table.add_row(exc.name, Text(exc.reference), Text("\n".join(locations) or "-"))
        logger.error(
            "%s Used in: %s. Fix the typo, or pin an existing branch, tag or commit SHA.",
            exc,
            ", ".join(locations) or "unknown location",
        )
    console.print(table)


def report_degraded_recommendations(actions: list[GithubAction]) -> list[GithubAction]:
    """Display actions whose recommendation could not follow the SemVer rules; return them."""
    degraded = sorted(
        (action for action in actions if action.warnings),
        key=lambda item: (item.name, item.actual.reference),
    )
    if not degraded:
        return []

    table = Table(title="Degraded recommendations", show_header=True, header_style="yellow")
    table.add_column("Action")
    table.add_column("Detail")
    for action in degraded:
        table.add_row(f"{action.name}@{action.actual.reference}", Text("\n".join(action.warnings)))
    console.print(table)
    return degraded


def warn_about_stale_actions(
    stale_actions: list[GithubAction],
    max_age: int,
    *,
    ignored_count: int = 0,
    elapsed: float | None = None,
) -> None:
    """Log warnings for actions whose min-age eligible tag exceeds the freshness threshold."""
    if max_age <= 0 and not stale_actions:
        return

    if not stale_actions:
        phase_status(
            "Checking tag freshness…",
            format_status_with_ignored("OK", ignored_count),
            elapsed=elapsed,
        )
        return

    phase_status(
        "Checking tag freshness…",
        format_status_with_ignored(f"{len(stale_actions)} stale", ignored_count),
        style="yellow",
        elapsed=elapsed,
    )

    table = Table(
        title=f"Stale tags (max-age {max_age} days)" if max_age > 0 else "Stale tags",
        show_header=True,
        header_style="yellow",
    )
    table.add_column("Action")
    table.add_column("Detail")

    for action in stale_actions:
        limit = action.effective_max_age(max_age)
        if not action.has_version_tags:
            detail = f"No version tag found; cannot verify freshness within {limit} days."
            table.add_row(action.name, detail)
            logger.warning(
                "No version tag found for action '%s'; cannot verify tag freshness within %d days.",
                action.name,
                limit,
            )
        elif action.min_age_tag_date is not None:
            age_days = (dt.datetime.now(dt.UTC) - action.min_age_tag_date.astimezone(dt.UTC)).days
            detail = f"{age_days} days old (limit: {limit} days)"
            table.add_row(action.name, detail)
            logger.error(
                "Min-age eligible tag for action '%s' is %d days old (limit: %d days).",
                action.name,
                age_days,
                limit,
            )
    console.print(table)


def _print_summary(  # noqa: PLR0913
    *,
    update_result: UpdateResult,
    stale_actions: list[GithubAction],
    node_version_violations: list[NodeVersionViolation],
    ignored_checks: list[IgnoredCheck],
    overridden_settings: list[OverriddenSetting],
    dry_run: bool,
    exit_code: int,
    degraded_actions: list[GithubAction] | None = None,
) -> None:
    """Print a final Rich Panel summarizing the run outcome."""
    parts: list[str] = []
    update_count = len(update_result.replacements)
    if update_count:
        verb = "proposed" if dry_run else "applied"
        parts.append(f"{update_count} update{'s' if update_count != 1 else ''} {verb}")
    else:
        parts.append("no updates")

    if stale_actions:
        parts.append(f"{len(stale_actions)} stale tag{'s' if len(stale_actions) != 1 else ''}")
    if node_version_violations:
        parts.append(
            f"{len(node_version_violations)} Node.js violation{'s' if len(node_version_violations) != 1 else ''}"
        )
    if degraded_actions:
        parts.append(f"{len(degraded_actions)} degraded recommendation{'s' if len(degraded_actions) != 1 else ''}")
    if ignored_checks:
        parts.append(f"{len(ignored_checks)} ignored check{'s' if len(ignored_checks) != 1 else ''}")
    if overridden_settings:
        parts.append(f"{len(overridden_settings)} override{'s' if len(overridden_settings) != 1 else ''}")

    parts.append(f"exit {exit_code}")
    border = "green" if exit_code == 0 else "red"
    console.print(Panel(" · ".join(parts), title="Summary", border_style=border))


@app.command(help="Scan for 'uses:' statements in GitHub Actions workflow and action definition files.")
def main(  # noqa: PLR0913
    ctx: typer.Context,
    *,  # to avoid ruff alert
    _version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Dry run mode",
            show_default=True,
            envvar="GH_ACTION_PULSE_DRY_RUN",
        ),
    ] = False,
    log_level: Annotated[
        LogLevel,
        typer.Option(
            "--log-level",
            help="Set the logging level (e.g., DEBUG, INFO, WARNING, ERROR, CRITICAL)",
            show_default=True,
            envvar="GH_ACTION_PULSE_LOG_LEVEL",
        ),
    ] = LogLevel.INFO,
    min_age_in_days: Annotated[
        int,
        typer.Option(
            "--min-age",
            help=f"Minimum age of actions to consider (in days, max {MAX_MIN_AGE})",
            show_default=True,
            callback=validate_min_age_cli,
            envvar="GH_ACTION_PULSE_MIN_AGE",
        ),
    ] = DEFAULT_MIN_AGE,
    max_age_in_days: Annotated[
        int,
        typer.Option(
            "--max-age",
            help="Fail when the min-age eligible upstream tag is older than this many days (0 disables the check)",
            show_default=True,
            callback=validate_max_age_cli,
            envvar="GH_ACTION_PULSE_MAX_AGE",
        ),
    ] = DEFAULT_MAX_AGE,
    minimum_nodejs_version: Annotated[
        int,
        typer.Option(
            "--minimum-nodejs-version",
            help=(
                "Fail when an action (or any of its composite/local dependencies) runs on a "
                "Node.js version below this major version (0 disables the check)"
            ),
            show_default=True,
            callback=validate_minimum_nodejs_version_cli,
            envvar="GH_ACTION_PULSE_MINIMUM_NODEJS_VERSION",
        ),
    ] = DEFAULT_MINIMUM_NODEJS_VERSION,
    jobs: Annotated[
        int,
        typer.Option(
            "--jobs",
            "-j",
            help="Number of actions looked up concurrently against the GitHub API",
            show_default=True,
            min=1,
            max=MAX_JOBS,
            envvar="GH_ACTION_PULSE_JOBS",
        ),
    ] = DEFAULT_JOBS,
) -> None:
    """Main function to scan for 'uses:' statements and analyze them."""
    configure_logging(log_level)

    try:
        token = get_github_token()
    except RuntimeError as e:
        error("Failed to get GitHub token")
        logger.exception("Failed to get GitHub token")
        raise typer.Exit(code=GITHUB_TOKEN_ERROR_EXIT_CODE) from e

    g, request_stats = create_github_client(ctx, token)

    scan_started = time.perf_counter()
    full_list_of_existing_actions = FullListOfExistingActions(
        search_configs=SEARCH_CONFIGS,
    )
    results = full_list_of_existing_actions.get_results()

    uniq_github_actions = UniqGithubActions()
    uniq_github_actions.init_from_full_list(results)
    phase_status(
        "Scanning workflows and action definitions…",
        "OK",
        elapsed=time.perf_counter() - scan_started,
    )
    console.print(
        f"  Found [cyan]{len(uniq_github_actions.get_actions())}[/cyan] unique actions "
        f"in [cyan]{len(results)}[/cyan] files"
    )

    try:
        with request_stats.phase("metadata"):
            uniq_github_actions.get_fully_qualified(g, min_age_in_days, jobs=jobs)
    except GithubActionArchivedError as exc:
        error(str(exc))
        _print_summary(
            update_result=UpdateResult(),
            stale_actions=[],
            node_version_violations=[],
            ignored_checks=[],
            overridden_settings=[],
            dry_run=dry_run,
            exit_code=ARCHIVED_ACTION_ERROR_EXIT_CODE,
        )
        raise typer.Exit(code=ARCHIVED_ACTION_ERROR_EXIT_CODE) from None
    except GithubActionReferencesNotFoundError as exc:
        error(f"{len(exc.errors)} action reference(s) do not exist upstream.")
        report_invalid_references(exc.errors, results)
        _print_summary(
            update_result=UpdateResult(),
            stale_actions=[],
            node_version_violations=[],
            ignored_checks=[],
            overridden_settings=[],
            dry_run=dry_run,
            exit_code=INVALID_REFERENCE_ERROR_EXIT_CODE,
        )
        raise typer.Exit(code=INVALID_REFERENCE_ERROR_EXIT_CODE) from None

    degraded_actions = report_degraded_recommendations(list(uniq_github_actions.get_actions()))

    stale_started = time.perf_counter()
    stale_actions = uniq_github_actions.get_stale_actions(max_age_in_days)
    max_age_ignored_count = (
        sum(1 for action in uniq_github_actions.get_actions() if action.ignores("max-age"))
        if max_age_in_days > 0
        else 0
    )
    warn_about_stale_actions(
        stale_actions,
        max_age_in_days,
        ignored_count=max_age_ignored_count,
        elapsed=time.perf_counter() - stale_started,
    )

    with request_stats.phase("nodejs"):
        node_version_violations = check_node_versions(g, uniq_github_actions, minimum_nodejs_version, jobs=jobs)

    ignored_checks = collect_ignored_checks(
        list(uniq_github_actions.get_actions()),
        max_age_enabled=max_age_in_days > 0,
        min_age_enabled=min_age_in_days > 0,
        nodejs_enabled=minimum_nodejs_version > 0,
    )
    report_ignored_checks(ignored_checks)

    overridden_settings = collect_overridden_settings(
        list(uniq_github_actions.get_actions()),
        min_age=min_age_in_days,
        max_age=max_age_in_days,
        minimum_nodejs_version=minimum_nodejs_version,
    )
    report_overridden_settings(overridden_settings)

    update_result = apply_recommended_updates(results, uniq_github_actions, dry_run=dry_run)

    if node_version_violations:
        _print_summary(
            update_result=update_result,
            stale_actions=stale_actions,
            node_version_violations=node_version_violations,
            ignored_checks=ignored_checks,
            overridden_settings=overridden_settings,
            dry_run=dry_run,
            exit_code=NODEJS_VERSION_ERROR_EXIT_CODE,
            degraded_actions=degraded_actions,
        )
        raise typer.Exit(code=NODEJS_VERSION_ERROR_EXIT_CODE)

    if stale_actions:
        _print_summary(
            update_result=update_result,
            stale_actions=stale_actions,
            node_version_violations=node_version_violations,
            ignored_checks=ignored_checks,
            overridden_settings=overridden_settings,
            dry_run=dry_run,
            exit_code=STALE_TAG_ERROR_EXIT_CODE,
            degraded_actions=degraded_actions,
        )
        raise typer.Exit(code=STALE_TAG_ERROR_EXIT_CODE)

    _print_summary(
        update_result=update_result,
        stale_actions=stale_actions,
        node_version_violations=node_version_violations,
        ignored_checks=ignored_checks,
        overridden_settings=overridden_settings,
        dry_run=dry_run,
        exit_code=0,
        degraded_actions=degraded_actions,
    )


# Run the main function when the script is executed directly (useful for vscode debugger)
if __name__ == "__main__":
    app()
