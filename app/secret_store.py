"""Keeps API keys in the system credential store, never in the settings file.

Windows uses Credential Manager and a Mac uses its Keychain, through the `keyring` package. Where there is no store,
such as a bare Linux server, a key can't be saved here: give it to the app as an environment variable instead.

Versions before 2.1 kept the key in settings.json, encrypted with Windows. migrate() moves those keys over once.
"""
import base64
import ctypes
import os
import sys

SERVICE = "PocketScribe"
ENV = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY",
       "local": "LOCAL_AI_API_KEY"}


class NoStore(RuntimeError):
    pass


def _keyring():
    import keyring
    return keyring


def set_key(name: str, value: str):
    try:
        if value:
            _keyring().set_password(SERVICE, name, value)
        elif _keyring().get_password(SERVICE, name) is not None:
            _keyring().delete_password(SERVICE, name)
    except Exception as e:
        raise NoStore("This computer has no safe place for keys. "
                      f"Set {ENV.get(name, 'the key')} in the environment instead.") from e


def get_key(name: str) -> str:
    try:
        saved = _keyring().get_password(SERVICE, name)
    except Exception:
        saved = None
    return saved or os.environ.get(ENV.get(name, ""), "")


def migrate(data: dict) -> bool:
    """Move keys that an older version kept in the settings. True if `data` changed."""
    changed = False
    for field, name in (("anthropic_key_enc", "anthropic"), ("openai_key_enc", "local")):
        stored = data.get(field)
        if not stored:
            if field in data:
                del data[field]
                changed = True
            continue
        plain = _unprotect(stored)
        if not plain:
            continue          # another Windows user's key: leave it, the person can paste it again
        try:
            set_key(name, plain)
        except NoStore:
            continue
        del data[field]
        changed = True
    return changed


# ------------------------------------------------------------------ reading what older versions wrote

class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_open(data: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    buf = ctypes.create_string_buffer(data, len(data))
    src = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    if not crypt32.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(out)):
        raise OSError("Windows could not decrypt the API key")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def _unprotect(stored: str) -> str:
    try:
        kind, _, data = stored.partition(":")
        raw = base64.b64decode(data)
        if kind == "dpapi" and sys.platform == "win32":
            return _dpapi_open(raw).decode("utf-8")
        return raw.decode("utf-8") if kind == "b64" else ""
    except Exception:
        return ""
