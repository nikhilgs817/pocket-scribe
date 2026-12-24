"""Opening Pocket Scribe from outside, behind Cloudflare Access (for example Google sign-in).

Off unless KTSCRIBE_PUBLIC_HOST is set. Then Cloudflare signs every request that comes in under that address, and this
checks the signature, the application, the expiry and the email address again. Half a setup stops the app from starting,
so it is never open without a sign-in.
"""
import os

import jwt

HEADER = "cf-access-jwt-assertion"
NEEDED = {"KTSCRIBE_CF_TEAM": "your team's address, like example.cloudflareaccess.com",
          "KTSCRIBE_CF_AUD": "the Application Audience (AUD) Tag of the Access application",
          "KTSCRIBE_ALLOWED_EMAILS": "who may come in, separated by commas"}


def from_outside(headers) -> bool:
    """Did this request pass through Cloudflare? A tunnel can hide that behind a local host name."""
    return any(h in headers for h in ("cf-ray", "cf-connecting-ip", HEADER))


class Access:
    def __init__(self, host: str, team: str, aud: str, emails: str, keys=None):
        self.host = host.strip().lower().removeprefix("https://").rstrip("/")
        self.issuer = "https://" + team.strip().lower().removeprefix("https://").rstrip("/")
        self.aud = aud.strip()
        self.emails = {e.strip().lower() for e in emails.split(",") if e.strip()}
        self._keys = keys or jwt.PyJWKClient(self.issuer + "/cdn-cgi/access/certs", lifespan=3600, timeout=5)

    def who(self, token: str | None) -> str | None:
        """The email address of a listed person with a valid token, else None. It may fetch Cloudflare's public keys."""
        if not token:
            return None
        try:
            claims = jwt.decode(token, self._keys.get_signing_key_from_jwt(token).key, algorithms=["RS256"], audience=self.aud,
                                issuer=self.issuer, leeway=30, options={"require": ["exp", "iat", "aud", "iss"]})
        except jwt.PyJWTError:
            return None
        email = str(claims.get("email", "")).lower()
        return email if email in self.emails else None


def from_env(env=os.environ) -> Access | None:
    host = env.get("KTSCRIBE_PUBLIC_HOST", "").strip()
    if not host:
        return None
    missing = [f"  {name}: {what}" for name, what in NEEDED.items() if not env.get(name, "").strip(" ,")]
    if missing:
        raise SystemExit("KTSCRIBE_PUBLIC_HOST is set, but the sign-in isn't. Pocket Scribe doesn't start without it. Also set:\n"
                         + "\n".join(missing))
    return Access(host, *(env[name] for name in NEEDED))
