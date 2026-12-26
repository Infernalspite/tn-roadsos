"""The same server behind a host's HTTPS proxy, such as Vercel, as one async (ASGI) app.

On a laptop the server answers only to localhost. A host ends HTTPS itself and passes a
public name, so here "the same site" is judged against that name instead.

The host may run several copies at once, and each has its own database. Nothing here
shares them, so a public copy is a showcase of the public screens, not a working service.
"""
import asyncio
from urllib.parse import parse_qsl, urlencode, urlsplit

from firstdoor import live


def original_target(target):
    """The address the visitor asked for, after a rewrite sent it to the one function."""
    parts = urlsplit(target)
    query = parse_qsl(parts.query, keep_blank_values=True)
    wanted = [value for name, value in query if name == "__path"]
    if not wanted:
        return target
    rest = urlencode([(name, value) for name, value in query if name != "__path"])
    return "/" + wanted[0].lstrip("/") + ("?" + rest if rest else "")


def _as_local(headers):
    """The visitor's headers as the laptop server expects to see them."""
    host, origin = headers.get("host", ""), headers.pop("origin", None)
    if origin not in (None, f"https://{host}"):
        headers["origin"] = "elsewhere"  # another site may not press these buttons
    headers["host"] = "localhost"
    # The host's proxy writes this header itself, so a visitor cannot choose it.
    headers["x-client"] = headers.get("x-forwarded-for", "").split(",")[0].strip()
    return headers


def asgi_for(app):
    async def site(scope, receive, send):
        if scope["type"] == "lifespan":
            while (await receive())["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            await send({"type": "lifespan.shutdown.complete"})
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        query = scope["query_string"].decode("latin-1")
        target = original_target(scope["path"] + ("?" + query if query else ""))
        body = bytearray()
        while True:
            message = await receive()
            body += message.get("body", b"")
            if not message.get("more_body") or len(body) > live.MAX_MEDIA:
                break
        if live.too_big(target, len(body)):
            status, pairs, content = 413, [("Content-Type", "text/plain")], b"too large"
        else:
            status, pairs, content = await asyncio.to_thread(
                live.respond, app, scope["method"], target, _as_local(headers), bytes(body))
        pairs.append(("X-Robots-Tag", "noindex"))  # a practice SOS button stays unlisted
        await send({"type": "http.response.start", "status": status, "headers": [
            (name.lower().encode("latin-1"),
             (value + "; Secure" if name == "Set-Cookie" else value).encode("latin-1"))
            for name, value in pairs]})
        await send({"type": "http.response.body", "body": content})

    return site
