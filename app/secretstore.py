"""Keep API keys and tokens out of the settings file in clear text.

Windows: encrypted with DPAPI for the current user; the blob is stored in settings.json.
Mac: stored in the user's login Keychain; settings.json only says "keychain".
"""

from __future__ import annotations

import os

from . import APP_NAME

WINDOWS = os.name == "nt"
IN_KEYCHAIN = "keychain"


def _keychain_set(name: str, text: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac only

    keyring.set_password(APP_NAME, name, text)


def _keychain_get(name: str) -> str | None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac only

    return keyring.get_password(APP_NAME, name)


def _keychain_delete(name: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac only
    from keyring.errors import PasswordDeleteError  # pyright: ignore[reportMissingImports]

    try:
        keyring.delete_password(APP_NAME, name)
    except PasswordDeleteError:
        pass  # nothing stored under that name


def protect(text: str, name: str) -> str:
    """What to write in settings.json for the secret called name."""
    if WINDOWS:
        from .dpapi import protect as dpapi_protect

        return dpapi_protect(text)
    if not text:
        _keychain_delete(name)
        return ""
    _keychain_set(name, text)
    return IN_KEYCHAIN


def unprotect(blob: str, name: str) -> str:
    """The secret back from what protect() wrote; ValueError or OSError when it cannot be read."""
    if not blob:
        return ""
    if WINDOWS:
        from .dpapi import unprotect as dpapi_unprotect

        return dpapi_unprotect(blob)
    if blob != IN_KEYCHAIN:
        raise ValueError("this secret was saved on another computer")
    return _keychain_get(name) or ""
