"""Keep API keys and tokens out of the settings file in clear text.

Windows: encrypted with DPAPI for the current user; the blob is stored in settings.json.
Mac: stored in the user's login Keychain; settings.json only says "keychain".
Linux: stored in the desktop keyring (Secret Service, e.g. gnome-keyring); settings.json
only says "keychain".
"""

from __future__ import annotations

import os
import sys

from . import APP_NAME

WINDOWS = os.name == "nt"
LINUX = sys.platform.startswith("linux")
IN_KEYCHAIN = "keychain"

# keyring's own advice ("install the keyrings.alt package") sends desktop users
# nowhere; name the packages that actually provide the Secret Service this app uses.
NO_SECRET_SERVICE = (
    "No keyring is available on this Linux system, so API keys cannot be stored "
    "securely. On Debian or Ubuntu install one with: "
    "sudo apt install gnome-keyring libsecret-1-0, then log out and back in."
)


def _keychain_set(name: str, text: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import NoKeyringError  # pyright: ignore[reportMissingImports]

    try:
        keyring.set_password(APP_NAME, name, text)
    except NoKeyringError as exc:
        if LINUX:  # a Mac always has its Keychain; this is the Linux "no backend" case
            raise ValueError(NO_SECRET_SERVICE) from exc
        raise


def _keychain_get(name: str) -> str | None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import NoKeyringError  # pyright: ignore[reportMissingImports]

    try:
        return keyring.get_password(APP_NAME, name)
    except NoKeyringError as exc:
        if LINUX:
            raise ValueError(NO_SECRET_SERVICE) from exc
        raise


def _keychain_delete(name: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import NoKeyringError, PasswordDeleteError  # pyright: ignore[reportMissingImports]

    try:
        keyring.delete_password(APP_NAME, name)
    except PasswordDeleteError:
        pass  # nothing stored under that name
    except NoKeyringError:
        if not LINUX:
            raise
        # No keyring at all: nothing can be stored, so nothing to delete -- and
        # clearing a key must not stop the user from saving their settings.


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
