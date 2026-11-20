"""``Server-Timing`` header on every response (RNF-BE-09).

``app`` is the whole request; when the request touched the database, the
``db-*`` entries split that time by phase (see ``app.core.db_timing``).

Times are measured on the server because measuring from the browser over the
event connection would mostly measure the network.
"""

import time

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.db_timing import measure


class ServerTimingMiddleware:
    """Pure ASGI middleware: adds ``Server-Timing: app;dur=<ms>[, db-...]``."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()

        with measure() as db_timings:

            async def send_with_timing(message: Message) -> None:
                if message["type"] == "http.response.start":
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    entries = [f"app;dur={elapsed_ms:.1f}"]
                    entries += db_timings.server_timing()
                    MutableHeaders(scope=message).append(
                        "Server-Timing", ", ".join(entries)
                    )
                await send(message)

            await self.app(scope, receive, send_with_timing)
