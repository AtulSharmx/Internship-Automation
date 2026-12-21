import pytest


@pytest.fixture(autouse=True)
def app_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("STARTUP_FINDER_HOME", str(home))
    return home


@pytest.fixture(autouse=True)
def memory_keychain(monkeypatch):
    """On a Mac secrets go to the Keychain; tests keep them in a dict instead."""
    from app import secretstore

    store: dict[str, str] = {}
    monkeypatch.setattr(secretstore, "_keychain_set", store.__setitem__)
    monkeypatch.setattr(secretstore, "_keychain_get", store.get)
    monkeypatch.setattr(secretstore, "_keychain_delete", lambda name: store.pop(name, None))
    return store
