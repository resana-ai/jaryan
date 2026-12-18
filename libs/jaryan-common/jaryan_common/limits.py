"""The largest request a service reads, and headers every answer carries."""

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADERS = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"), (b"x-frame-options", b"DENY")]


class TooLarge(HTTPException):
    """An HTTP error, so that the application answers 413 itself when the length was not announced."""

    def __init__(self) -> None:
        super().__init__(413, "Request too large")


class Limits:
    def __init__(self, app: ASGIApp, *, max_body: int) -> None:
        self.app, self.max_body = app, max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        read, started = 0, False

        async def counted() -> Message:
            nonlocal read
            message = await receive()
            read += len(message.get("body") or b"")
            if read > self.max_body:
                raise TooLarge
            return message

        async def marked(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message["headers"] = [*message.get("headers", []), *HEADERS]
            await send(message)

        length = dict(scope["headers"]).get(b"content-length", b"0")
        try:
            if length.isdigit() and int(length) > self.max_body:
                raise TooLarge
            await self.app(scope, counted, marked)
        except TooLarge:
            if started:
                raise
            body = {"type": "about:blank", "title": "Request too large", "status": 413}
            await JSONResponse(body, 413, media_type="application/problem+json")(scope, receive, marked)
