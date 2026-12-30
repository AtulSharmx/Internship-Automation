"""User settings: what to search for, how hard, and where things go."""

from __future__ import annotations

import json
import logging
import os
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import APP_NAME
from .paths import AppPaths, documents_dir
from .secretstore import IN_KEYCHAIN, protect, unprotect

log = logging.getLogger(__name__)

SIZE_ID_PREFIX = "form-input--companySizes--"
# (Wellfound filter id suffix, label, min people, max people)
SIZE_BUCKETS: list[tuple[str, str, int, int]] = [
    ("SIZE_1_10", "1-10", 1, 10),
    ("SIZE_11_50", "11-50", 11, 50),
    ("SIZE_51_200", "51-200", 51, 200),
    ("SIZE_201_500", "201-500", 201, 500),
    ("SIZE_501_1000", "501-1000", 501, 1000),
    ("SIZE_1001_5000", "1001-5000", 1001, 5000),
    ("SIZE_5000_PLUS", "5000+", 5001, 10_000_000),
]
_BUCKET_INDEX = {suffix: i for i, (suffix, *_rest) in enumerate(SIZE_BUCKETS)}
BROWSERS = ("msedge", "chrome")


def _browsers() -> tuple[str, ...]:
    """The browser choices valid on this platform; Firefox is a Linux option."""
    if sys.platform.startswith("linux"):
        return (*BROWSERS, "firefox")
    return BROWSERS


def _default_browser() -> str:
    """Edge comes with Windows and Chrome with a Mac; on Linux the app ships its own Firefox, so that is the default."""
    if sys.platform.startswith("linux"):
        return "firefox"
    return "chrome" if sys.platform == "darwin" else "msedge"


def _default_exports() -> str:
    moved = os.getenv("STARTUP_FINDER_HOME", "").strip()
    if moved:  # a moved data folder (dev, tests) keeps its Excel files with it
        return str(Path(moved) / "Excel")
    return str(documents_dir() / APP_NAME)


@dataclass
class AppSettings:
    size_from: str = "SIZE_1_10"
    size_to: str = "SIZE_1_10"
    new_per_run: int = 25
    delay_seconds: float = 2.0
    retries: int = 2
    retry_incomplete: bool = True
    find_emails: bool = True
    people_pages: int = 2
    use_yc: bool = True  # also take hiring companies from Y Combinator's list
    contact_role: str = "founder"  # whose email: founder, tech or hiring
    browser: str = field(default_factory=_default_browser)
    telegram_token: str = ""
    telegram_chat_id: str = ""
    telegram_notify: bool = True
    apollo_api_key: str = ""
    # Used to write emails to founders; the app never sends them.
    profile_name: str = ""
    profile_want: str = ""
    profile_about: str = ""
    profile_link: str = ""
    groq_api_key: str = ""
    exports_dir: str = field(default_factory=_default_exports)

    def _buckets(self) -> list[tuple[str, str, int, int]]:
        return SIZE_BUCKETS[_BUCKET_INDEX[self.size_from] : _BUCKET_INDEX[self.size_to] + 1]

    def size_ids(self) -> tuple[str, ...]:
        return tuple(SIZE_ID_PREFIX + bucket[0] for bucket in self._buckets())

    def size_labels(self) -> tuple[str, ...]:
        return tuple(f"{bucket[1]} employees" for bucket in self._buckets())

    def size_range(self) -> tuple[int, int]:
        buckets = self._buckets()
        return buckets[0][2], buckets[-1][3]

    def validate(self) -> AppSettings:
        if self.size_from not in _BUCKET_INDEX or self.size_to not in _BUCKET_INDEX:
            raise ValueError("Team size must be one of Wellfound's size options.")
        if _BUCKET_INDEX[self.size_from] > _BUCKET_INDEX[self.size_to]:
            raise ValueError("Team size 'from' must not be larger than 'to'.")
        _check_range("New startups per run", self.new_per_run, 1, 200)
        _check_range("Delay between pages", self.delay_seconds, 0.5, 60)
        _check_range("Retries per page", self.retries, 0, 5)
        _check_range("People pages per company", self.people_pages, 1, 5)
        if self.contact_role not in ("founder", "tech", "hiring"):
            raise ValueError("Whose email must be Founder, Tech lead or Hiring.")
        allowed = _browsers()
        if self.browser not in allowed:
            names = {"msedge": "Edge", "chrome": "Chrome", "firefox": "Firefox"}
            listed = [names[b] for b in allowed]
            raise ValueError(f"Browser must be {', '.join(listed[:-1])} or {listed[-1]}.")
        if not str(self.exports_dir).strip():
            raise ValueError("Choose a folder for the Excel files.")
        for label, value, most in (
            ("Your name", self.profile_name, 80),
            ("The job you want", self.profile_want, 80),
            ("About you", self.profile_about, 400),
            ("Your link", self.profile_link, 300),
        ):
            if len(value) > most:
                raise ValueError(f"{label} must be at most {most} characters.")
        link = self.profile_link.strip()
        if link and not link.lower().startswith(("https://", "http://")):
            raise ValueError("Your link must start with https://")
        chat = self.telegram_chat_id.strip()
        if chat and not chat.lstrip("-").isdigit():
            raise ValueError("Telegram chat id must be a number.")
        return self

    def public_dict(self) -> dict:
        data = asdict(self)
        data["telegram_token"] = "set" if self.telegram_token else ""
        data["apollo_api_key"] = "set" if self.apollo_api_key else ""
        data["groq_api_key"] = "set" if self.groq_api_key else ""
        return data


def _check_range(label: str, value, low, high) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{label} must be between {low:g} and {high:g}.")


def coerce(data: dict, base: AppSettings | None = None) -> AppSettings:
    """Build settings from loose data; each bad field keeps the base value."""
    result = AppSettings(**asdict(base)) if base else AppSettings()
    for f in fields(AppSettings):
        if f.name not in data:
            continue
        default = getattr(result, f.name)
        raw = data[f.name]
        try:
            if isinstance(default, bool):
                value = (
                    raw if isinstance(raw, bool) else str(raw).lower() in {"1", "true", "yes", "on"}
                )
            elif isinstance(default, int):
                value = int(raw)
            elif isinstance(default, float):
                value = float(raw)
            else:
                value = str(raw)
        except TypeError, ValueError:
            continue
        candidate = AppSettings(**{**asdict(result), f.name: value})
        try:
            candidate.validate()
        except ValueError:
            continue
        result = candidate
    return result


# Each secret: the settings field, the key it is stored under, and its log label.
_SECRET_FIELDS = (
    ("telegram_token", "telegram_token_protected", "Telegram token"),
    ("apollo_api_key", "apollo_api_key_protected", "Apollo API key"),
    ("groq_api_key", "groq_api_key_protected", "Groq key"),
)

# Keyring pointers whose plaintext a load could not read (locked or broken
# keyring), keyed by settings file. A read that failed is not a delete:
# save_settings writes these back instead of letting an empty field wipe a
# credential that is still stored. The entry goes away as soon as a read or a
# real save works for that field again.
_UNREADABLE: dict[str, dict[str, str]] = {}


def load_settings(paths: AppPaths) -> AppSettings:
    try:
        data = json.loads(paths.settings_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return AppSettings()
    except OSError, ValueError:
        log.warning("settings file unreadable, using defaults")
        return AppSettings()
    if not isinstance(data, dict):
        return AppSettings()
    stored = {name: data.pop(key, "") for name, key, _ in _SECRET_FIELDS}
    for name in stored:
        data.pop(name, None)  # a plaintext copy from an old version is never trusted
    settings = coerce(data)
    kept = _UNREADABLE.get(str(paths.settings_file), {})
    for name, _, label in _SECRET_FIELDS:
        raw = stored[name]
        try:
            setattr(settings, name, unprotect(raw, name))
        except OSError, ValueError:
            if raw == IN_KEYCHAIN:
                # The credential is still in the keyring; only the read failed.
                # Keep the pointer so a later save cannot wipe what we could not see.
                kept[name] = raw
                log.warning("stored %s could not be read; it was kept, not cleared", label)
            else:
                kept.pop(name, None)
                log.warning("stored %s could not be decrypted; it was cleared", label)
        else:
            kept.pop(name, None)  # a good read leaves nothing to preserve
    if kept:
        _UNREADABLE[str(paths.settings_file)] = kept
    else:
        _UNREADABLE.pop(str(paths.settings_file), None)
    return settings


def save_settings(paths: AppPaths, settings: AppSettings, clear: Iterable[str] = ()) -> None:
    settings.validate()
    data = asdict(settings)
    key_file = str(paths.settings_file)
    # A copy: the live map is only updated once the file below is safely
    # written, so a failed write cannot leave the registry claiming a key is
    # gone that a failed save already stored in the keyring.
    kept = dict(_UNREADABLE.get(key_file, {}))
    # What the file already records: only a recorded credential is worth a
    # keyring call, so a plain save of empty fields cannot fail while the
    # keyring is locked.
    try:
        previous = json.loads(paths.settings_file.read_text(encoding="utf-8"))
    except OSError, ValueError:
        previous = {}
    if not isinstance(previous, dict):
        previous = {}
    for name, key, _ in _SECRET_FIELDS:
        value = data.pop(name)
        if name in clear:
            kept.pop(name, None)  # an explicit clear always runs protect() below
        elif not value and kept.get(name):
            # The field is empty only because the keyring could not be read at
            # load time: keep the pointer instead of deleting a credential the
            # user never asked to clear. An explicit clear arrives as "clear".
            data[key] = kept[name]
            continue
        elif not value and not previous.get(key):
            # Nothing is stored under this name: write the empty field without
            # touching the keyring at all.
            data[key] = ""
            continue
        data[key] = protect(value, name)
        kept.pop(name, None)  # a real save (or a real clear) ends the unreadable state
    paths.settings_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = paths.settings_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(paths.settings_file)
    if kept:
        _UNREADABLE[key_file] = kept
    else:
        _UNREADABLE.pop(key_file, None)


def kept_secrets(paths: AppPaths) -> set[str]:
    """Secrets still stored in the keyring that the last load could not read."""
    kept = _UNREADABLE.get(str(paths.settings_file), {})
    return {name for name, _, _ in _SECRET_FIELDS if name in kept}
