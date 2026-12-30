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
# keyring 25 raises these two instead of NoKeyringError: the user dismissing the
# unlock prompt, and a backend that cannot start. load_settings and the settings
# save only catch OSError and ValueError, so they are translated here too.
KEYRING_LOCKED = (
    "The desktop keyring is locked, so API keys cannot be read or stored. "
    "Unlock it (GNOME Keyring or KWallet) and try again."
)
KEYRING_UNAVAILABLE = (
    "The desktop keyring could not be used, so API keys cannot be stored "
    "securely. Check that a keyring (GNOME Keyring or KWallet) is running."
)


def _readable(exc: Exception) -> ValueError:
    """The ValueError form of a keyring backend failure, for settings.py to catch."""
    from keyring.errors import InitError, KeyringLocked  # pyright: ignore[reportMissingImports]

    if isinstance(exc, KeyringLocked):
        return ValueError(KEYRING_LOCKED)
    if isinstance(exc, InitError):
        return ValueError(KEYRING_UNAVAILABLE)
    return ValueError(NO_SECRET_SERVICE)


def _keychain_set(name: str, text: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import InitError, KeyringLocked, NoKeyringError  # pyright: ignore[reportMissingImports]

    try:
        keyring.set_password(APP_NAME, name, text)
    except (NoKeyringError, KeyringLocked, InitError) as exc:
        if LINUX:  # a Mac always has its Keychain; these are the Linux backend cases
            raise _readable(exc) from exc
        raise


def _keychain_get(name: str) -> str | None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import InitError, KeyringLocked, NoKeyringError  # pyright: ignore[reportMissingImports]

    try:
        return keyring.get_password(APP_NAME, name)
    except (NoKeyringError, KeyringLocked, InitError) as exc:
        if LINUX:
            raise _readable(exc) from exc
        raise


def _keychain_delete(name: str) -> None:
    import keyring  # pyright: ignore[reportMissingImports]  # installed on Mac and Linux
    from keyring.errors import InitError, KeyringLocked, NoKeyringError, PasswordDeleteError  # pyright: ignore[reportMissingImports]

    try:
        keyring.delete_password(APP_NAME, name)
    except PasswordDeleteError:
        pass  # nothing stored under that name
    except (NoKeyringError, KeyringLocked, InitError) as exc:
        if not LINUX:
            raise
        if isinstance(exc, NoKeyringError):
            # No keyring at all: nothing can be stored, so nothing to delete --
            # and clearing a key must not stop the user from saving their settings.
            return
        # Locked or broken keyring: the entry may still be there. Fail loudly
        # instead of pretending the delete worked.
        raise _readable(exc) from exc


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
