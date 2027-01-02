"""Sign-in for an app on a server: Google (or any OpenID Connect provider), or a gateway's signed token, plus a list of
the email addresses that may come in. Copy this file unchanged into a Python app (FastAPI or Starlette).

    door = ccsignin.Door("MY_APP", "My App")             # reads MY_APP_SERVER, MY_APP_PUBLIC_URL and so on
    if door.server:
        app.add_middleware(ccsignin.Guard, door=door)    # every request goes through it

Everything comes from the environment. A half-made set-up lets nobody in and says which setting is missing.

  <APP>_SERVER=1                     on a server. Off, the door does nothing and the app keeps its own rules
  <APP>_PUBLIC_URL                   the address people open. Any other host name is refused
  <APP>_ALLOWED_EMAILS               who may come in, with commas between. Empty lets nobody in
  <APP>_OIDC_CLIENT_ID, _SECRET      sign-in with Google, or set <APP>_OIDC_ISSUER for another provider
  <APP>_GATEWAY_JWKS_URL, _AUDIENCE, _ISSUER   or: a gateway such as Cloudflare Access signs people in
  <APP>_SESSION_KEY                  32 random characters or more, so a restart signs nobody out
  <APP>_SESSION_HOURS                how long a sign-in lasts (24)

Needs PyJWT[crypto]. /healthz and /readyz answer without sign-in and show no data. /mcp is never reachable here.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode, urlsplit

import jwt
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse

KIT_VERSION = "1.0.0"
START, BACK, OUT = "/signin", "/signin/callback", "/signin/out"


class SignInError(Exception):
    pass


def _secure(address: str) -> bool:
    url = urlsplit(address)
    return bool(url.hostname) and (url.scheme == "https" or (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1")))


def _get_json(url: str, form: dict | None = None) -> dict:
    data = urlencode(form).encode() if form else None
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Accept": "application/json"}), timeout=15) as r:
        found = json.loads(r.read(1_000_000))
    if not isinstance(found, dict):
        raise ValueError("not an object")
    return found


class Door:
    def __init__(self, prefix: str, app_name: str, env=None):
        self.prefix, self.app_name, self._env = prefix, app_name, os.environ if env is None else env
        given = self._get("SESSION_KEY").encode()
        self._key = given if len(given) >= 32 else secrets.token_bytes(32)      # a short one is not used
        self._jwks: dict[str, jwt.PyJWKClient] = {}
        self._found: tuple[float, dict] = (0.0, {})
        self.server = self._get("SERVER").lower() in ("1", "true", "yes", "on")
        self.url = self._get("PUBLIC_URL").rstrip("/")
        self.allowed = {e.strip().lower() for e in self._get("ALLOWED_EMAILS").replace(";", ",").split(",") if "@" in e}
        self.hours = int(self._get("SESSION_HOURS")) if self._get("SESSION_HOURS").isdigit() else 24
        self.issuer = (self._get("OIDC_ISSUER") or "https://accounts.google.com").rstrip("/")
        self.gateway = any(self._get(n) for n in ("GATEWAY_JWKS_URL", "GATEWAY_AUDIENCE", "GATEWAY_ISSUER"))
        self.cookie = prefix.lower() + "_session"
        self.flow = prefix.lower() + "_flow"

    def _get(self, name: str) -> str:
        return str(self._env.get(f"{self.prefix}_{name}", "")).strip()

    def problem(self) -> str:
        """The missing setting, or nothing when sign-in is whole."""
        p, url = self.prefix, urlsplit(self.url)
        if not url.hostname:
            return f"Set {p}_PUBLIC_URL to the address people open, such as https://app.example.com."
        if not _secure(self.url):
            return f"{p}_PUBLIC_URL must start with https://."
        if not self.allowed:
            return f"Set {p}_ALLOWED_EMAILS to the addresses that may sign in."
        wanted = ("GATEWAY_JWKS_URL", "GATEWAY_AUDIENCE", "GATEWAY_ISSUER") if self.gateway else ("OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET")
        missing = [f"{p}_{n}" for n in wanted if not self._get(n)]
        if missing:
            return f"Set {' and '.join(missing)}."
        keys = ("GATEWAY_JWKS_URL", self._get("GATEWAY_JWKS_URL")) if self.gateway else ("OIDC_ISSUER", self.issuer)
        return "" if _secure(keys[1]) else f"{p}_{keys[0]} must start with https://."    # who someone is, is proved from there

    # -- signed cookies

    def _sign(self, data: dict) -> str:
        body = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode()
        return body + "." + hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest()

    def _read(self, value: str | None, kind: str) -> dict:
        body, _, mac = (value or "").partition(".")
        if not body or not hmac.compare_digest(mac.encode(), hmac.new(self._key, body.encode(), hashlib.sha256).hexdigest().encode()):
            return {}
        data = json.loads(base64.urlsafe_b64decode(body))
        return data if data.get("kind") == kind and data.get("until", 0) > time.time() else {}

    def session(self, email: str) -> str:
        return self._sign({"email": email, "until": int(time.time()) + self.hours * 3600, "kind": "session"})

    # -- who is asking

    def _verify(self, token: str, jwks_url: str, audience: str, issuers: list[str]) -> dict:
        client = self._jwks.setdefault(jwks_url, jwt.PyJWKClient(jwks_url, cache_keys=True, timeout=10))
        try:
            return jwt.decode(token, client.get_signing_key_from_jwt(token).key, algorithms=["RS256", "ES256"], audience=audience,
                              issuer=issuers, options={"require": ["exp", "aud", "iss"]}, leeway=30)
        except jwt.PyJWTError as e:
            raise SignInError(f"The sign-in token wasn't accepted ({type(e).__name__}).") from None

    def who(self, cookies, headers) -> str | None:
        """The signed-in address, checked against the list on every request. None when nobody allowed is signed in."""
        if self.problem():
            return None
        if self.gateway:
            token = headers.get(self._get("GATEWAY_HEADER") or "cf-access-jwt-assertion", "")
            if not token:
                return None
            try:
                claims = self._verify(token, self._get("GATEWAY_JWKS_URL"), self._get("GATEWAY_AUDIENCE"), [self._get("GATEWAY_ISSUER")])
            except SignInError:
                return None
            email = str(claims.get("email", ""))
        else:
            email = self._read(cookies.get(self.cookie), "session").get("email", "")
        return email.lower() if email.lower() in self.allowed else None

    # -- the OpenID Connect round trip

    def _discover(self) -> dict:
        at, found = self._found
        if time.time() - at > 3600:
            try:
                found = _get_json(self.issuer + "/.well-known/openid-configuration")
            except (OSError, ValueError):
                raise SignInError("The sign-in provider couldn't be reached.") from None
            if not all(_secure(str(found.get(k, ""))) for k in ("authorization_endpoint", "token_endpoint", "jwks_uri")):
                raise SignInError("The sign-in provider's addresses aren't secure.")
            self._found = (time.time(), found)
        return found

    def start(self) -> tuple[str, str]:
        """(where to send the browser, the cookie that ties the answer to this browser)."""
        state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        query = urlencode({"client_id": self._get("OIDC_CLIENT_ID"), "response_type": "code", "scope": "openid email",
                           "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
                           "redirect_uri": self.url + BACK, "prompt": "select_account"})
        flow = self._sign({"state": state, "nonce": nonce, "verifier": verifier, "until": int(time.time()) + 600, "kind": "flow"})
        return f"{self._discover()['authorization_endpoint']}?{query}", flow

    def finish(self, code: str, state: str, cookie: str | None) -> str:
        """The signed-in address, or why not."""
        flow = self._read(cookie, "flow")
        if not flow or not code or not hmac.compare_digest(state.encode(), flow["state"].encode()):
            raise SignInError("That sign-in expired. Start again.")
        found = self._discover()
        try:
            token = _get_json(found["token_endpoint"], {
                "grant_type": "authorization_code", "code": code, "redirect_uri": self.url + BACK,
                "client_id": self._get("OIDC_CLIENT_ID"), "client_secret": self._get("OIDC_CLIENT_SECRET"),
                "code_verifier": flow["verifier"]})["id_token"]
        except (OSError, ValueError, KeyError):
            raise SignInError("The sign-in provider didn't accept the sign-in.") from None
        # Google names itself with or without the https:// in front
        names = [found.get("issuer", self.issuer), self.issuer, self.issuer.removeprefix("https://")]
        claims = self._verify(token, found["jwks_uri"], self._get("OIDC_CLIENT_ID"), names)
        email = str(claims.get("email", "")).lower()
        if not hmac.compare_digest(str(claims.get("nonce", "")).encode(), flow["nonce"].encode()):
            raise SignInError("That sign-in expired. Start again.")
        if claims.get("email_verified") not in (True, "true") or email not in self.allowed:
            raise SignInError("This address isn't on the list of people who may sign in.")
        return email


class Guard:
    """ASGI middleware in front of the whole app. Nothing behind it is reached without a listed, signed-in person."""

    def __init__(self, app, door: Door, ready=lambda: True):
        self.app, self.door, self.ready = app, door, ready

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            request = Request({**scope, "type": "http", "method": "GET"})
            if await self._problem(request, browser_write=True):
                return await send({"type": "websocket.close", "code": 1008})
            return await self.app(scope, receive, send)
        request = Request(scope, receive)
        answer = await self._answer(request)
        await (answer or self.app)(scope, receive, send)

    async def _problem(self, request: Request, browser_write: bool) -> str:
        if request.headers.get("host", "").lower() != urlsplit(self.door.url).netloc.lower():
            return "host"
        if browser_write and request.headers.get("origin", self.door.url) != self.door.url:
            return "origin"
        return "" if await run_in_threadpool(self.door.who, request.cookies, request.headers) else "who"

    async def _answer(self, request: Request):
        door, path = self.door, request.url.path
        if path == "/healthz":
            return JSONResponse({"ok": True})
        if path == "/readyz":
            ok = await run_in_threadpool(self.ready)
            return JSONResponse({"ok": bool(ok)}, status_code=200 if ok else 503)
        if door.problem():
            return self._say(request, f"Sign-in isn't set up, so nobody can come in. {door.problem()}", 503)
        if request.headers.get("host", "").lower() != urlsplit(door.url).netloc.lower():
            return self._say(request, f"Open {door.app_name} at its public address.", 403)
        if not door.gateway and path in (START, BACK, OUT):
            return await self._sign_in(request, path)
        why = await self._problem(request, request.method not in ("GET", "HEAD", "OPTIONS"))
        if why == "origin":
            return JSONResponse({"detail": "Not from another website."}, status_code=403)
        if why and door.gateway:
            return self._say(request, "The gateway didn't say who you are, or you aren't on the list.", 403)
        if why and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
            return RedirectResponse(START)
        if why:
            return JSONResponse({"detail": "Signed out. Load the page again to sign in."}, status_code=401)
        if path.rstrip("/") == "/mcp" or path.startswith("/mcp/"):
            return JSONResponse({"detail": "Not here."}, status_code=404)
        return None

    async def _sign_in(self, request: Request, path: str):
        door, safe = self.door, self.door.url.startswith("https:")
        if path == OUT:
            answer = self._say(request, "You are signed out.", 200)
            answer.delete_cookie(door.cookie)
            return answer
        try:
            if path == START:
                url, flow = await run_in_threadpool(door.start)
                answer = RedirectResponse(url)
                answer.set_cookie(door.flow, flow, max_age=600, httponly=True, samesite="lax", secure=safe)
                return answer
            q = request.query_params
            email = await run_in_threadpool(door.finish, q.get("code", ""), q.get("state", ""), request.cookies.get(door.flow))
        except SignInError as e:
            return self._say(request, str(e), 403)
        answer = RedirectResponse("/")
        answer.delete_cookie(door.flow)
        answer.set_cookie(door.cookie, door.session(email), max_age=door.hours * 3600, httponly=True, samesite="lax", secure=safe)
        return answer

    def _say(self, request: Request, text: str, status: int):
        if "text/html" not in request.headers.get("accept", ""):
            return JSONResponse({"detail": text}, status_code=status)
        again = "" if self.door.gateway or self.door.problem() else f'<p><a href="{START}">Sign in</a></p>'
        return HTMLResponse(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<meta name="color-scheme" content="light dark">'
            f"<title>{html.escape(self.door.app_name)}</title>"
            '<body style="font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:20vh auto;padding:0 1rem">'
            f"<h1>{html.escape(self.door.app_name)}</h1><p>{html.escape(text)}</p>{again}", status_code=status,
            headers={"Cache-Control": "no-store"})
