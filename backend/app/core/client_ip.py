"""Client IP behind the FastAPI Cloud proxies (CA-B-01-07).

In production uvicorn trusts ``X-Forwarded-For`` from anyone and puts its
*first* entry in ``request.client.host``. The client writes that entry, so a
forged header gave every attempt a new IP and bypassed the login limiter
(verified on 19 Nov 2026, see ``docs/decisions.md``).

Each proxy appends the address it saw. The edge proxy appends the real client,
and the internal proxies after it append their own addresses, which are the
same for every client (verified on 20 Nov 2026). Internal proxies use private
addresses, so the client is the last *public* entry: the ones before it were
written by the client, the ones after it by our proxies.
"""

import ipaddress

from starlette.requests import Request

UNKNOWN_CLIENT = "unknown"


def _forwarded_for_entries(request: Request) -> list[str]:
    # A proxy may send the header more than once; together they form one list.
    forwarded_for = ",".join(request.headers.getlist("x-forwarded-for"))
    return [entry.strip() for entry in forwarded_for.split(",") if entry.strip()]


def _is_public(entry: str) -> bool:
    try:
        return ipaddress.ip_address(entry).is_global
    except ValueError:
        return False


def get_client_ip(request: Request) -> str:
    for entry in reversed(_forwarded_for_entries(request)):
        if _is_public(entry):
            return entry
    # No proxy (local runs and tests): the connection is the client.
    if request.client:
        return request.client.host
    return UNKNOWN_CLIENT


def describe_forwarded_for(request: Request) -> str:
    """TEMPORARY diagnostic (20 Nov 2026): the shape of the header, no addresses.

    Confirms in production how many proxies append to the header. Remove it
    once the structure is verified (``rf.md`` §10, row CA-B-01-07).
    """
    entries = _forwarded_for_entries(request)
    flags = [_is_public(entry) for entry in entries]
    return f"x-forwarded-for: {len(entries)} entries, global={flags}"
