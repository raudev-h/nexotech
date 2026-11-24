"""GitHub account verification (spec 002-postulaciones §6.3).

Calls ``GET /users/{username}`` and maps the answer to an ``AccountCheck``.
Anything the spec table does not foresee counts as ``UNAVAILABLE`` and
``verify_user`` never raises. Each call writes at most one log record, with the
provider and the HTTP status only: never the username, the URL, the token or
the response body (spec §6.3, §12).
"""

import logging
import os
from datetime import UTC, datetime
from urllib.parse import quote

import httpx

from app.core.ports import (
    AccountCheck,
    AccountCheckOutcome,
    GitHubReadError,
    GitHubReadErrorKind,
    LanguageShares,
    RepositoryInfo,
    TreeEntry,
)

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"
GITHUB_ACCEPT_HEADER = "application/vnd.github+json"
GITHUB_API_VERSION = "2022-11-28"
GITHUB_RAW_ACCEPT_HEADER = "application/vnd.github.raw+json"
GITHUB_USER_AGENT = "nexotech-backend"
# Per-request deadline of the reader (spec 003 §10).
GITHUB_READ_TIMEOUT_SECONDS = 10


def _is_rate_limited(response: httpx.Response) -> bool:
    """Tell a rate-limit answer from a plain 403/429 by its headers."""
    return (
        response.headers.get("x-ratelimit-remaining") == "0"
        or "retry-after" in response.headers
    )


def _request_headers(token: str, accept: str = GITHUB_ACCEPT_HEADER) -> dict[str, str]:
    return {
        "Accept": accept,
        "X-GitHub-Api-Version": GITHUB_API_VERSION,
        "User-Agent": GITHUB_USER_AGENT,
        "Authorization": f"Bearer {token}",
    }


def _check_from_ok_body(response: httpx.Response) -> AccountCheck:
    """Map a 200 response body to an ``AccountCheck``."""
    try:
        body = response.json()
    except ValueError:
        body = None  # Not JSON: handled as an unexpected response below.

    match body:
        case {"type": "User", "login": str(login)}:
            # Keep the login GitHub returns: it fixes the letter case the
            # applicant typed (spec §6.2).
            return AccountCheck(AccountCheckOutcome.VALID, canonical_username=login)
        case {"type": "Organization"}:
            return AccountCheck(AccountCheckOutcome.ACCOUNT_IS_ORGANIZATION)
        case _:
            logger.error("Unexpected GitHub response: HTTP %s", response.status_code)
            return AccountCheck(AccountCheckOutcome.UNAVAILABLE)


async def verify_user(client: httpx.AsyncClient, username: str) -> AccountCheck:
    """Check that ``username`` is a GitHub user account (not an organization).

    The token is read from the environment on every call and sent in this
    request's headers, never set on the shared client, so it only travels in
    the requests that need it, whatever else the client is later used for.
    """
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    # A non-ASCII token cannot go in an HTTP header: treat it as missing.
    if not token or not token.isascii():
        logger.error(
            "GITHUB_TOKEN is not set or is not a valid token: "
            "GitHub accounts cannot be verified"
        )
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    headers = _request_headers(token)
    # Callers validate the username format; quoting it as well keeps "../" or
    # "?" from changing the GitHub path the token is sent to.
    url = f"{GITHUB_API_URL}/users/{quote(username, safe='')}"
    try:
        response = await client.get(url, headers=headers)
    except httpx.TransportError as exc:  # Includes timeouts and network down.
        # Log the exception type only: its text can include the URL (the
        # username) or, for header errors, the token itself.
        logger.warning("GitHub request failed: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)
    except httpx.HTTPError as exc:  # Decoding errors, etc.
        logger.error("Unexpected GitHub response: %s", type(exc).__name__)
        return AccountCheck(AccountCheckOutcome.UNAVAILABLE)

    status = response.status_code
    match status:
        case 200:
            return _check_from_ok_body(response)
        case 404:
            return AccountCheck(AccountCheckOutcome.USER_NOT_FOUND)
        case 401:
            logger.error("GitHub rejected GITHUB_TOKEN: HTTP %s", status)
        case 403 | 429 if _is_rate_limited(response):
            logger.warning("GitHub rate limit exhausted: HTTP %s", status)
        case _ if status >= 500:
            logger.warning("GitHub server error: HTTP %s", status)
        case _:
            logger.error("Unexpected GitHub response: HTTP %s", status)
    return AccountCheck(AccountCheckOutcome.UNAVAILABLE)


# --- Reader (spec 003 §6.3, §6.5, plan P-01, P-13, P-16) ----------------------


class _MalformedResponseError(Exception):
    """A GitHub answer is not shaped as the reader expects."""


def _parse_datetime_utc(value: object) -> datetime:
    """Parse an ISO 8601 string into an aware UTC datetime (naive means UTC)."""
    if not isinstance(value, str):
        raise _MalformedResponseError("not a string")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _non_empty_str(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise _MalformedResponseError("not a non-empty string")
    return value


def _bool(value: object) -> bool:
    if not isinstance(value, bool):
        raise _MalformedResponseError("not a bool")
    return value


def _repository_from_json(item: object) -> RepositoryInfo | None:
    """Map one repo of the listing; ``None`` for an empty repo (spec 003 §7.1).

    Raises ``_MalformedResponseError`` when the item is not shaped as expected.
    """
    if not isinstance(item, dict):
        raise _MalformedResponseError("not an object")
    owner = item.get("owner")
    if not isinstance(owner, dict):
        raise _MalformedResponseError("no owner")
    full_name = _non_empty_str(item.get("full_name"))
    url = _non_empty_str(item.get("html_url"))
    owner_login = _non_empty_str(owner.get("login"))
    is_fork = _bool(item.get("fork"))
    is_archived = _bool(item.get("archived"))
    # An empty repository has no push and no default branch yet.
    if "pushed_at" not in item or "default_branch" not in item:
        raise _MalformedResponseError("missing key")
    if item["pushed_at"] is None or item["default_branch"] is None:
        return None
    return RepositoryInfo(
        full_name=full_name,
        url=url,
        default_branch=_non_empty_str(item["default_branch"]),
        last_activity_at=_parse_datetime_utc(item["pushed_at"]),
        is_fork=is_fork,
        is_archived=is_archived,
        owner=owner_login,
    )


def _remaining_from_rate_limit_json(body: object) -> int:
    """Read ``resources.core.remaining``; ``_MalformedResponseError`` if it is not a count."""
    try:
        remaining = body["resources"]["core"]["remaining"]  # type: ignore[index]
    except (KeyError, TypeError):
        raise _MalformedResponseError("no remaining") from None
    if type(remaining) is not int or remaining < 0:
        raise _MalformedResponseError("remaining is not a count")
    return remaining


_DOT_SEGMENTS = ("", ".", "..")


def _reject_unsafe_segments(*segments: str) -> None:
    """Refuse empty, ``.`` and ``..`` segments before any request is made.

    HTTP clients collapse them, which would send the token to another path.
    """
    if any(segment in _DOT_SEGMENTS for segment in segments):
        logger.warning("GitHub request refused: unsafe path segment")
        raise GitHubReadError(GitHubReadErrorKind.REPOSITORY)


def _repo_path(full_name: str) -> str:
    """``/repos/{owner}/{repo}`` with each part quoted.

    ``full_name`` must be exactly two non-empty parts, none of them ``.`` or
    ``..``; otherwise ``GitHubReadError(REPOSITORY)`` is raised, with no request.
    """
    parts = full_name.split("/")
    if len(parts) != 2:
        _reject_unsafe_segments("")
    _reject_unsafe_segments(*parts)
    return f"/repos/{quote(parts[0], safe='')}/{quote(parts[1], safe='')}"


def _byte_count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise _MalformedResponseError("not a byte count")
    return value


def _language_shares(body: object) -> dict[str, float]:
    """Convert ``{language: bytes}`` to ``{language: percent}``."""
    if not isinstance(body, dict):
        raise _MalformedResponseError("not an object")
    counts = {str(name): _byte_count(count) for name, count in body.items()}
    total = sum(counts.values())
    if total == 0:
        return dict.fromkeys(counts, 0.0)
    return {name: count * 100 / total for name, count in counts.items()}


def _tree_entry_from_json(item: object) -> TreeEntry:
    if not isinstance(item, dict):
        raise _MalformedResponseError("not an object")
    path = _non_empty_str(item.get("path"))
    kind = item.get("type")
    if not isinstance(kind, str):
        raise _MalformedResponseError("no type")
    if kind != "blob":
        return TreeEntry(path=path, is_file=False, size_bytes=None)
    return TreeEntry(path=path, is_file=True, size_bytes=_byte_count(item.get("size")))


def _tree_from_json(body: object) -> list[TreeEntry]:
    if not isinstance(body, dict) or not isinstance(body.get("tree"), list):
        raise _MalformedResponseError("no tree")
    return [_tree_entry_from_json(item) for item in body["tree"]]


_PINNED_QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          nameWithOwner
          url
          isFork
          isArchived
          pushedAt
          owner { login }
          defaultBranchRef { name }
        }
      }
    }
  }
}
"""


def _pinned_repository_from_json(node: object) -> RepositoryInfo | None:
    """Map one pinned node; ``None`` for an empty repo (spec 003 §7.1).

    ``_pinned_nodes_from_json`` skips the ``{}`` nodes before calling this.
    """
    if not isinstance(node, dict):
        raise _MalformedResponseError("not an object")
    owner = node.get("owner")
    if not isinstance(owner, dict):
        raise _MalformedResponseError("no owner")
    full_name = _non_empty_str(node.get("nameWithOwner"))
    url = _non_empty_str(node.get("url"))
    owner_login = _non_empty_str(owner.get("login"))
    is_fork = _bool(node.get("isFork"))
    is_archived = _bool(node.get("isArchived"))
    if "pushedAt" not in node or "defaultBranchRef" not in node:
        raise _MalformedResponseError("missing key")
    pushed_at = node["pushedAt"]
    branch_ref = node["defaultBranchRef"]
    if pushed_at is None or branch_ref is None:
        return None
    if not isinstance(branch_ref, dict):
        raise _MalformedResponseError("bad default branch")
    return RepositoryInfo(
        full_name=full_name,
        url=url,
        default_branch=_non_empty_str(branch_ref.get("name")),
        last_activity_at=_parse_datetime_utc(pushed_at),
        is_fork=is_fork,
        is_archived=is_archived,
        owner=owner_login,
    )


def _pinned_nodes_from_json(body: object) -> list[RepositoryInfo]:
    """Repositories of a GraphQL answer; GitHub answers 200 even on failure."""
    if not isinstance(body, dict):
        raise _MalformedResponseError("not an object")
    if "errors" in body and (not isinstance(body["errors"], list) or body["errors"]):
        raise _MalformedResponseError("graphql errors")
    try:
        nodes = body["data"]["user"]["pinnedItems"]["nodes"]
    except (KeyError, TypeError):
        raise _MalformedResponseError("no nodes") from None
    if not isinstance(nodes, list):
        raise _MalformedResponseError("nodes is not a list")
    # A pinned gist (or anything that is not a repository) arrives as ``{}``.
    repositories = [
        _pinned_repository_from_json(node)
        for node in nodes
        if not (isinstance(node, dict) and not node)
    ]
    return [repository for repository in repositories if repository is not None]


class HttpGitHubReader:
    """``GitHubReader`` over GitHub: REST (listing, rate limit, repo reads, bio)
    and GraphQL (pinned repositories).

    Every failure is a ``GitHubReadError``; logs carry the HTTP status or the
    exception class only, never the user, repository, URL or token (spec §14).
    """

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        self._last_rate_limit_remaining: int | None = None

    @property
    def last_rate_limit_remaining(self) -> int | None:
        return self._last_rate_limit_remaining

    async def rate_limit_remaining(self) -> int:
        response = await self._request("/rate_limit")
        try:
            return _remaining_from_rate_limit_json(response.json())
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None

    async def list_repositories(self, username: str) -> list[RepositoryInfo]:
        # Quoting keeps "../" or "?" from changing the path the token goes to.
        response = await self._request(
            f"/users/{quote(username, safe='')}/repos",
            params={"type": "owner", "sort": "pushed", "per_page": "100"},
            not_found_ok=True,
        )
        if response.status_code == 404:
            return []  # Unknown user: not an error (spec 003 §6.3).
        try:
            body = response.json()
            if not isinstance(body, list):
                raise _MalformedResponseError("not a list")
            repositories = [_repository_from_json(item) for item in body]
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None
        return [repository for repository in repositories if repository is not None]

    async def list_pinned_repositories(self, username: str) -> list[RepositoryInfo]:
        # The user travels as a GraphQL variable, never inside the query text.
        response = await self._request(
            "/graphql",
            method="POST",
            json_body={"query": _PINNED_QUERY, "variables": {"login": username}},
        )
        try:
            return _pinned_nodes_from_json(response.json())
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None

    async def get_bio(self, username: str) -> str | None:
        # Imported here: code_hosts imports this module at load time.
        from app.integrations.code_hosts import get_verify_timeout_seconds

        response = await self._request(
            f"/users/{quote(username, safe='')}",
            not_found_ok=True,
            timeout=get_verify_timeout_seconds(),
        )
        if response.status_code == 404:
            return None  # Unknown user: not an error (spec 003 §6.3).
        try:
            body = response.json()
            if not isinstance(body, dict) or "bio" not in body:
                raise _MalformedResponseError("no bio")
            bio = body["bio"]
            if bio is not None and not isinstance(bio, str):
                raise _MalformedResponseError("bio is not a string")
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None
        return "" if bio is None else bio

    async def get_languages(self, full_name: str) -> LanguageShares:
        response = await self._request(
            f"{_repo_path(full_name)}/languages", repository_failures=True
        )
        try:
            return _language_shares(response.json())
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None

    async def get_tree(self, full_name: str, branch: str) -> list[TreeEntry]:
        repo_path = _repo_path(full_name)
        _reject_unsafe_segments(branch)
        response = await self._request(
            f"{repo_path}/git/trees/{quote(branch, safe='')}",
            params={"recursive": "1"},
            repository_failures=True,
        )
        try:
            return _tree_from_json(response.json())
        except (ValueError, _MalformedResponseError):
            raise self._unexpected_body(response) from None

    async def get_file(self, full_name: str, branch: str, path: str) -> str | None:
        repo_path = _repo_path(full_name)
        segments = path.split("/")
        _reject_unsafe_segments(*segments)
        encoded_path = "/".join(quote(segment, safe="") for segment in segments)
        response = await self._request(
            f"{repo_path}/contents/{encoded_path}",
            params={"ref": branch},
            accept=GITHUB_RAW_ACCEPT_HEADER,
            repository_failures=True,
        )
        try:
            # Strict UTF-8 whatever charset the response declares.
            return response.content.decode("utf-8")
        except UnicodeDecodeError:
            return None  # Not text: the service skips the file (spec 003 §6.3).

    def _unexpected_body(self, response: httpx.Response) -> GitHubReadError:
        logger.error("Unexpected GitHub response: HTTP %s", response.status_code)
        return GitHubReadError(
            GitHubReadErrorKind.UNEXPECTED, status_code=response.status_code
        )

    async def _request(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
        not_found_ok: bool = False,
        accept: str = GITHUB_ACCEPT_HEADER,
        repository_failures: bool = False,
        method: str = "GET",
        json_body: dict[str, object] | None = None,
        timeout: float = GITHUB_READ_TIMEOUT_SECONDS,
    ) -> httpx.Response:
        """GET (or POST with a JSON body) ``path``; return the 200 (or accepted 404), else raise.

        With ``repository_failures``, 404, 409 and any 3xx raise ``REPOSITORY``.
        """
        # Read on every call and sent per request, never set on the shared client.
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not token or not token.isascii():
            logger.error(
                "GITHUB_TOKEN is not set or is not a valid token: GitHub cannot be read"
            )
            raise GitHubReadError(GitHubReadErrorKind.TOKEN_REJECTED)

        try:
            response = await self._client.request(
                method,
                f"{GITHUB_API_URL}{path}",
                params=params,
                json=json_body,
                headers=_request_headers(token, accept),
                timeout=timeout,
            )
        except httpx.UnsupportedProtocol as exc:  # A bad URL, not a network failure.
            logger.error("Unexpected GitHub failure: %s", type(exc).__name__)
            raise GitHubReadError(GitHubReadErrorKind.UNEXPECTED) from None
        except httpx.TransportError as exc:
            logger.warning("GitHub request failed: %s", type(exc).__name__)
            raise GitHubReadError(GitHubReadErrorKind.TRANSIENT) from None
        except Exception as exc:  # noqa: BLE001 - Redirect loops, decoding, bad URL, etc.
            # The text can include the URL or the token: log the class only.
            logger.error("Unexpected GitHub failure: %s", type(exc).__name__)
            raise GitHubReadError(GitHubReadErrorKind.UNEXPECTED) from None

        self._remember_rate_limit(response)
        status = response.status_code
        if status == 200 or (status == 404 and not_found_ok):
            return response
        if repository_failures and (status in (404, 409) or 300 <= status < 400):
            logger.warning("GitHub repository not readable: HTTP %s", status)
            raise GitHubReadError(GitHubReadErrorKind.REPOSITORY, status_code=status)
        raise GitHubReadError(self._classify_failure(response), status_code=status)

    def _remember_rate_limit(self, response: httpx.Response) -> None:
        # The spec §6.5 reserve protects the REST ``core`` bucket: GraphQL
        # (and any other resource) has its own quota, so it is ignored here.
        resource = response.headers.get("x-ratelimit-resource")
        if resource is not None and resource != "core":
            return
        value = response.headers.get("x-ratelimit-remaining", "")
        # A missing or odd header keeps the previous value.
        if value.isascii() and value.isdigit():
            self._last_rate_limit_remaining = int(value)

    @staticmethod
    def _classify_failure(response: httpx.Response) -> GitHubReadErrorKind:
        status = response.status_code
        if status == 401:
            logger.error("GitHub rejected GITHUB_TOKEN: HTTP %s", status)
            return GitHubReadErrorKind.TOKEN_REJECTED
        if status in (403, 429) and _is_rate_limited(response):
            logger.warning("GitHub rate limit exhausted: HTTP %s", status)
            return GitHubReadErrorKind.RATE_LIMITED
        if status >= 500:
            logger.warning("GitHub server error: HTTP %s", status)
            return GitHubReadErrorKind.TRANSIENT
        logger.error("Unexpected GitHub response: HTTP %s", status)
        return GitHubReadErrorKind.UNEXPECTED


def new_github_reader(client: httpx.AsyncClient | None = None) -> HttpGitHubReader:
    """A new reader per use: each one keeps its own ``last_rate_limit_remaining``.

    Wraps the process-wide HTTP client unless one is given.
    """
    if client is None:
        # Imported here: code_hosts imports this module at load time.
        from app.integrations.code_hosts import get_http_client

        client = get_http_client()
    return HttpGitHubReader(client)
