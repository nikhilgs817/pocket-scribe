import os
import subprocess
import sys
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import access, config, main

HOST, TEAM, AUD = "scribe.example.com", "example.cloudflareaccess.com", "a" * 64
KEY, OTHER = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2))
ENV = {"KTSCRIBE_PUBLIC_HOST": HOST, "KTSCRIBE_CF_TEAM": TEAM, "KTSCRIBE_CF_AUD": AUD, "KTSCRIBE_ALLOWED_EMAILS": "Me@example.com, "}


class Keys:
    def get_signing_key_from_jwt(self, token):
        jwt.get_unverified_header(token)
        return type("K", (), {"key": KEY.public_key()})


def token(key=KEY, algorithm="RS256", **claims):
    now = int(time.time())
    return jwt.encode({"iss": f"https://{TEAM}", "aud": [AUD], "iat": now, "exp": now + 600, "email": "me@example.com", **claims}, key, algorithm)


@pytest.fixture
def door(monkeypatch):
    monkeypatch.setattr(main, "ACCESS", access.Access(HOST, TEAM, AUD, ENV["KTSCRIBE_ALLOWED_EMAILS"], Keys()))
    return lambda path="/api/version", host=HOST, method="GET", **h: TestClient(main.app, base_url=f"https://{host}").request(
        method, path, headers={k.replace("_", "-"): v for k, v in h.items()}).status_code


def test_a_listed_person_comes_in(door):
    assert door(cf_access_jwt_assertion=token()) == 200
    assert door("/", cf_access_jwt_assertion=token()) == 200
    assert door("/static/app.js", cf_access_jwt_assertion=token(email="ME@example.com")) == 200


@pytest.mark.parametrize("bad", [
    lambda: token(email="someone@example.com"), lambda: token(email=None), lambda: token(aud=["b" * 64]),
    lambda: token(iss="https://other.cloudflareaccess.com"), lambda: token(exp=int(time.time()) - 60), lambda: token(key=OTHER),
    lambda: token(key="s" * 32, algorithm="HS256"), lambda: token(key=None, algorithm="none"), lambda: "nonsense", lambda: ""])
def test_everyone_else_stays_out(door, bad):
    for path in ("/api/version", "/", "/static/app.js"):
        assert door(path, cf_access_jwt_assertion=bad()) == 403


def test_the_tunnel_can_not_pass_for_this_computer(door):
    assert door() == 403
    assert door(host="127.0.0.1") == 200
    assert door(host="127.0.0.1", cf_ray="1") == 403
    assert door(host="127.0.0.1", cf_ray="1", cf_access_jwt_assertion=token()) == 200
    assert door(host="other.example.com", cf_access_jwt_assertion=token()) == 403


def test_another_website_and_mcp_stay_out(door):
    assert door(cf_access_jwt_assertion=token(), origin="https://bad.example") == 403
    assert door(cf_access_jwt_assertion=token(), origin=f"https://{HOST}") == 200
    assert door("/mcp", method="POST", cf_access_jwt_assertion=token()) == 404


def test_without_the_setting_nothing_comes_through_a_tunnel():
    assert access.from_env({}) is None and main.ACCESS is None
    client = TestClient(main.app, base_url="http://127.0.0.1")
    assert client.get("/api/version").status_code == 200
    assert client.get("/api/version", headers={"cf-ray": "1"}).status_code == 403
    assert client.get("/api/version", headers={"host": HOST}).status_code == 403


@pytest.mark.parametrize("name", list(access.NEEDED))
def test_half_a_setup_does_not_start(name, tmp_path):
    env = {**os.environ, **ENV, name: " ", "KTSCRIBE_DATA": str(tmp_path), "KTSCRIBE_PORT": "8799"}
    done = subprocess.run([sys.executable, "run.py", "--no-browser"], cwd=config.ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode and name in done.stderr
