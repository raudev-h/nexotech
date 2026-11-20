"""Client IP behind the FastAPI Cloud proxy (CA-B-01-07).

In production uvicorn trusts ``X-Forwarded-For`` from anyone and puts its
*first* entry in ``request.client.host``. The client writes that entry, so a
forged header gave every attempt a new IP and bypassed the login limiter
(verified on 19 Nov 2026, see ``docs/decisions.md``). Each proxy appends the
address it saw, so only the entries added by our own proxies cannot be forged.
"""

from starlette.requests import Request

# Proxies in front of the app that append to X-Forwarded-For. FastAPI Cloud
# does not document it; one is the assumption verified after deploying.
TRUSTED_PROXY_HOPS = 1
UNKNOWN_CLIENT = "unknown"


def get_client_ip(request: Request) -> str:
    # A proxy may send the header more than once; together they form one list.
    forwarded_for = ",".join(request.headers.getlist("x-forwarded-for"))
    entries = [entry.strip() for entry in forwarded_for.split(",") if entry.strip()]
    if len(entries) >= TRUSTED_PROXY_HOPS:
        return entries[-TRUSTED_PROXY_HOPS]
    # No proxy (local runs and tests): the connection is the client.
    if request.client:
        return request.client.host
    return UNKNOWN_CLIENT
