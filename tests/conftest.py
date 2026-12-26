import keyring
import pytest
from keyring.backend import KeyringBackend


class MemoryKeys(KeyringBackend):
    priority = 1

    def __init__(self):
        self.kept = {}

    def get_password(self, service, name):
        return self.kept.get((service, name))

    def set_password(self, service, name, value):
        self.kept[(service, name)] = value

    def delete_password(self, service, name):
        del self.kept[(service, name)]


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    """Tests never touch this computer's real credential store."""
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "LOCAL_AI_API_KEY", "CC_AIBRIDGE_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    before, memory = keyring.get_keyring(), MemoryKeys()
    keyring.set_keyring(memory)
    yield memory
    keyring.set_keyring(before)


@pytest.fixture(autouse=True)
def windows_startup(monkeypatch):
    """Tests never touch this computer's real start-up entries, and see the job on every system."""
    from app import startup
    memory = startup._Memory()
    monkeypatch.setattr(startup, "store", memory)
    monkeypatch.setattr(startup, "supported", lambda: True)
    return memory
