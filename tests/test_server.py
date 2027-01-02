"""On a server: nobody in unless sign-in is whole and the address is on the list."""
import time
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import ccsignin, config, hub, main

URL = "https://scribe.example.com"
KEY, OTHER = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2))
OIDC = {"KTSCRIBE_SERVER": "1", "KTSCRIBE_PUBLIC_URL": URL, "KTSCRIBE_ALLOWED_EMAILS": "Sam@example.com",
        "KTSCRIBE_OIDC_CLIENT_ID": "client", "KTSCRIBE_OIDC_CLIENT_SECRET": "not-a-real-secret"}
GATEWAY = {**{k: v for k, v in OIDC.items() if "OIDC" not in k}, "KTSCRIBE_GATEWAY_JWKS_URL": "https://team.example.com/certs",
           "KTSCRIBE_GATEWAY_AUDIENCE": "aud1", "KTSCRIBE_GATEWAY_ISSUER": "https://team.example.com"}
FOUND = {"authorization_endpoint": "https://id.example.com/auth", "token_endpoint": "https://id.example.com/token",
         "jwks_uri": "https://id.example.com/keys", "issuer": "https://accounts.google.com"}


class Keys:
    def get_signing_key_from_jwt(self, token):
        jwt.get_unverified_header(token)
        return type("K", (), {"key": KEY.public_key()})()


def token(key=KEY, **claims):
    return jwt.encode({"exp": time.time() + 300, **claims}, key, algorithm="RS256")


@pytest.fixture
def site(monkeypatch):
    monkeypatch.setattr(ccsignin.jwt, "PyJWKClient", lambda *a, **k: Keys())

    def make(env=OIDC, **change):
        door = ccsignin.Door("KTSCRIBE", "Pocket Scribe", {**env, **change})
        monkeypatch.setattr(main, "DOOR", door)
        wrapped = ccsignin.Guard(main.app, door, main._ready)
        client = TestClient(wrapped, base_url=URL, client=("203.0.113.9", 5000), follow_redirects=False)
        client.door = door
        return client
    return make


@pytest.mark.parametrize("missing", [k for k in OIDC if k != "KTSCRIBE_SERVER"])
def test_half_a_setup_lets_nobody_in_and_names_the_setting(site, missing):
    client = site(**{missing: ""})
    r = client.get("/api/version")
    assert r.status_code == 503 and missing in r.json()["detail"]
    assert client.get("/").status_code == 503
    assert client.get("/healthz").json() == {"ok": True}


@pytest.mark.parametrize("name", ["KTSCRIBE_GATEWAY_JWKS_URL", "KTSCRIBE_PUBLIC_URL"])
def test_nothing_is_trusted_over_plain_http(site, name):
    assert f"{name} must start with https://" in site(GATEWAY, **{name: "http://team.example.com"}).get("/").json()["detail"]


def test_a_request_can_not_pass_for_this_computer(site):
    client = site()
    for host in ("127.0.0.1", "localhost:8766", "other.example.com"):
        assert client.get("/api/version", headers={"host": host}).status_code == 403
    assert client.get("/api/version").status_code == 401
    assert client.get("/static/app.js").status_code == 401
    assert client.get("/", headers={"accept": "text/html"}).headers["location"] == "/signin"
    client.cookies.set(client.door.cookie, "eyJ9.forged")
    assert client.get("/api/version").status_code == 401


def round_trip(client, monkeypatch, email="sam@example.com", verified=True, nonce=None, key=KEY):
    sent = {}

    def fetch(url, form=None):
        if form is None:
            return FOUND
        sent.update(form)
        return {"id_token": token(key, aud="client", iss="https://accounts.google.com", email=email, email_verified=verified,
                                  nonce=nonce or asked["nonce"])}
    monkeypatch.setattr(ccsignin, "_get_json", fetch)
    asked = {k: v[0] for k, v in parse_qs(urlsplit(client.get("/signin").headers["location"]).query).items()}
    assert asked["redirect_uri"] == URL + "/signin/callback" and asked["code_challenge_method"] == "S256"
    r = client.get("/signin/callback", params={"code": "c", "state": asked["state"]})
    assert sent["code_verifier"]
    return r


def test_a_listed_person_signs_in_and_is_checked_every_time(site, monkeypatch):
    client = site()
    r = round_trip(client, monkeypatch)
    assert r.headers["location"] == "/"
    cookie = next(c for c in r.headers.get_list("set-cookie") if client.door.cookie in c)
    assert "Secure" in cookie and "HttpOnly" in cookie
    assert client.get("/api/version").status_code == 200 and client.get("/").status_code == 200
    assert client.post("/api/trash", headers={"origin": "https://bad.example"}).status_code == 403
    assert client.post("/mcp").status_code == 404
    client.door.allowed.clear()
    client.door.allowed.add("someone@example.com")
    assert client.get("/api/version").status_code == 401


@pytest.mark.parametrize("bad", [{"email": "eve@example.com"}, {"verified": False}, {"nonce": "x"}, {"key": OTHER}])
def test_everyone_else_stays_out(site, monkeypatch, bad):
    client = site()
    assert round_trip(client, monkeypatch, **bad).status_code == 403
    assert client.get("/api/version").status_code == 401


def test_an_answer_for_another_browser_is_refused(site, monkeypatch):
    client = site()
    monkeypatch.setattr(ccsignin, "_get_json", lambda *a, **k: FOUND)
    client.get("/signin")
    assert client.get("/signin/callback?code=c&state=wrong").status_code == 403


def test_a_session_ends(site):
    client = site(KTSCRIBE_SESSION_HOURS="0")
    client.cookies.set(client.door.cookie, client.door.session("sam@example.com"))
    assert client.get("/api/version").status_code == 401


def test_a_gateway_signs_people_in(site):
    client = site(GATEWAY)
    good = {"aud": "aud1", "iss": "https://team.example.com", "email": "sam@example.com"}
    ask = lambda t: client.get("/api/version", headers={"cf-access-jwt-assertion": t}).status_code    # noqa: E731
    assert ask(token(**good)) == 200
    for bad in (token(**{**good, "email": "eve@example.com"}), token(**{**good, "aud": "other"}), token(OTHER, **good), "nonsense", ""):
        assert ask(bad) == 403
    assert client.get("/signin").status_code == 403


def test_a_live_connection_needs_the_same_sign_in():
    app = FastAPI()

    @app.websocket("/live")
    async def live(ws: WebSocket):
        await ws.accept()
        await ws.send_text("in")
    door = ccsignin.Door("KTSCRIBE", "Pocket Scribe", OIDC)
    client = TestClient(ccsignin.Guard(app, door), base_url=URL)
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/live", headers={"host": "scribe.example.com"}):
        pass
    cookie = {"host": "scribe.example.com", "cookie": f"{door.cookie}={door.session('sam@example.com')}"}
    with client.websocket_connect("/live", headers=cookie) as ws:
        assert ws.receive_text() == "in"
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/live", headers={**cookie, "origin": "https://bad.example"}):
        pass


def test_a_container_is_updated_and_stopped_from_outside(site, monkeypatch):
    monkeypatch.setattr(config, "SERVER", True)
    assert "update" not in hub.shown() and "update" not in hub.view()["jobs"] and "backup" in hub.daily()
    client = site()
    client.cookies.set(client.door.cookie, client.door.session("sam@example.com"))
    assert client.post("/api/quit").status_code == 409


def test_the_version_is_the_same_everywhere():
    from pathlib import Path
    from app import __version__
    root = Path(main.__file__).resolve().parent.parent
    for file, said in (("deploy/chart/Chart.yaml", f'appVersion: "{__version__}"'), ("deploy/chart/Chart.yaml", f"\nversion: {__version__}"),
                       ("compose.yaml", f"pocket-scribe:{__version__}"), ("CHANGELOG.md", f"## {__version__} "),
                       ("docs/SERVER.md", f"pocket-scribe-{__version__}.tgz")):
        assert said in (root / file).read_text(encoding="utf-8"), file
