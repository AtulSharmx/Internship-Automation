import json
import sys
from pathlib import Path

import pytest

from app.paths import AppPaths
from app.settings import AppSettings, load_settings, save_settings


@pytest.fixture
def paths():
    p = AppPaths.default()
    p.ensure()
    return p


def test_defaults_round_trip(paths):
    save_settings(paths, AppSettings())
    assert load_settings(paths) == AppSettings()


def test_missing_file_loads_defaults(paths):
    assert load_settings(paths) == AppSettings()


def test_size_ids_span_buckets():
    s = AppSettings(size_from="SIZE_1_10", size_to="SIZE_51_200")
    assert s.size_ids() == (
        "form-input--companySizes--SIZE_1_10",
        "form-input--companySizes--SIZE_11_50",
        "form-input--companySizes--SIZE_51_200",
    )
    assert s.size_range() == (1, 200)
    assert s.size_labels() == ("1-10 employees", "11-50 employees", "51-200 employees")


def test_reversed_size_range_rejected():
    with pytest.raises(ValueError, match="Team size"):
        AppSettings(size_from="SIZE_51_200", size_to="SIZE_1_10").validate()


def test_unknown_size_bucket_rejected():
    with pytest.raises(ValueError, match="Team size"):
        AppSettings(size_from="SIZE_9").validate()


def test_out_of_range_new_per_run_rejected():
    with pytest.raises(ValueError, match="between 1 and 200"):
        AppSettings(new_per_run=201).validate()


def test_bad_browser_rejected():
    with pytest.raises(ValueError, match="Browser"):
        AppSettings(browser="safari").validate()


def test_corrupt_file_loads_defaults(paths):
    paths.settings_file.write_text("{not json", encoding="utf-8")
    assert load_settings(paths) == AppSettings()


def test_bad_field_falls_back(paths):
    paths.settings_file.write_text(
        json.dumps({"new_per_run": "abc", "delay_seconds": 3, "people_pages": 999}),
        encoding="utf-8",
    )
    s = load_settings(paths)
    assert s.new_per_run == 25
    assert s.delay_seconds == 3.0
    assert s.people_pages == 2


def test_token_encrypted_on_disk(paths):
    token = "123456:ABC-secret-token"
    save_settings(paths, AppSettings(telegram_token=token, telegram_chat_id="42"))
    raw = paths.settings_file.read_text(encoding="utf-8")
    assert token not in raw
    loaded = load_settings(paths)
    assert loaded.telegram_token == token
    assert loaded.telegram_chat_id == "42"


def test_save_rejects_invalid(paths):
    with pytest.raises(ValueError):
        save_settings(paths, AppSettings(retries=9))
    assert not paths.settings_file.exists()


def test_public_dict_hides_token():
    data = AppSettings(telegram_token="secret").public_dict()
    assert data["telegram_token"] == "set"
    assert "secret" not in json.dumps(data)
    assert AppSettings().public_dict()["telegram_token"] == ""


def test_paths_live_under_home(paths, app_home):
    assert paths.home == app_home
    assert paths.apollo_db.is_relative_to(app_home)
    assert paths.wellfound_profile.is_dir()


def test_moved_data_folder_also_keeps_excel_files_out_of_documents(app_home):
    # Dev and smoke runs set STARTUP_FINDER_HOME; their Excel files must not land in the user's real folder.
    assert Path(AppSettings().exports_dir) == app_home / "Excel"


def test_apollo_api_key_encrypted_on_disk_and_hidden(paths):
    key = "fake-apollo-test-value"
    save_settings(paths, AppSettings(apollo_api_key=key))
    assert key not in paths.settings_file.read_text(encoding="utf-8")
    assert load_settings(paths).apollo_api_key == key
    data = AppSettings(apollo_api_key=key).public_dict()
    assert data["apollo_api_key"] == "set"
    assert key not in json.dumps(data)


def test_a_settings_file_from_before_the_credit_setting_was_removed_still_loads(paths):
    paths.settings_file.write_text(
        json.dumps({"new_per_run": 12, "credits_per_run": 5}), encoding="utf-8"
    )
    s = load_settings(paths)
    assert s.new_per_run == 12
    assert "credits_per_run" not in s.public_dict()


def test_contact_role_must_be_one_of_the_choices():
    import pytest

    from app.settings import AppSettings

    assert AppSettings().contact_role == "founder"
    AppSettings(contact_role="tech").validate()
    with pytest.raises(ValueError, match="Whose email"):
        AppSettings(contact_role="intern").validate()


def test_groq_key_is_stored_encrypted(tmp_path, monkeypatch):
    from app.paths import AppPaths
    from app.settings import AppSettings, load_settings, save_settings

    monkeypatch.setenv("STARTUP_FINDER_HOME", str(tmp_path))
    paths = AppPaths.default()
    save_settings(paths, AppSettings(groq_api_key="gsk_secret", profile_name="Riya"))
    assert "gsk_secret" not in paths.settings_file.read_text(encoding="utf-8")
    loaded = load_settings(paths)
    assert loaded.groq_api_key == "gsk_secret" and loaded.profile_name == "Riya"


def test_profile_link_must_be_a_web_address():
    import pytest

    from app.settings import AppSettings

    AppSettings(profile_link="https://github.com/riya").validate()
    with pytest.raises(ValueError, match="link"):
        AppSettings(profile_link="javascript:alert(1)").validate()


def test_on_a_mac_keys_live_in_the_keychain_not_the_settings_file(
    paths, monkeypatch, memory_keychain
):
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    save_settings(paths, AppSettings(apollo_api_key="ak-123", telegram_token="tg-9"))
    text = paths.settings_file.read_text(encoding="utf-8")
    assert "ak-123" not in text and "tg-9" not in text
    assert memory_keychain == {"apollo_api_key": "ak-123", "telegram_token": "tg-9"}
    loaded = load_settings(paths)
    assert loaded.apollo_api_key == "ak-123" and loaded.telegram_token == "tg-9"
    save_settings(paths, AppSettings())  # clearing a key removes it from the Keychain
    assert memory_keychain == {}


def test_a_windows_secret_copied_to_a_mac_is_cleared_not_crashed(paths, monkeypatch):
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    paths.settings_file.write_text(
        json.dumps({"apollo_api_key_protected": "AQAAANCMnd8B"}), encoding="utf-8"
    )
    assert load_settings(paths).apollo_api_key == ""


def test_on_a_mac_data_lives_in_application_support(monkeypatch, tmp_path):
    monkeypatch.delenv("STARTUP_FINDER_HOME")
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert (
        AppPaths.default().home == tmp_path / "Library" / "Application Support" / "Startup Finder"
    )


def test_a_mac_drives_chrome_by_default(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert AppSettings().browser == "chrome"
    monkeypatch.setattr(sys, "platform", "win32")
    assert AppSettings().browser == "msedge"


def test_a_linux_drives_firefox_by_default(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert AppSettings().browser == "firefox"


def test_firefox_is_a_browser_choice_only_on_linux(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert AppSettings(browser="firefox").validate().browser == "firefox"
    for other in ("win32", "darwin"):
        monkeypatch.setattr(sys, "platform", other)
        with pytest.raises(ValueError, match="Edge or Chrome"):
            AppSettings(browser="firefox").validate()


def test_switching_to_firefox_is_saved_and_loaded(paths, monkeypatch, memory_keychain):
    monkeypatch.setattr(sys, "platform", "linux")
    save_settings(paths, AppSettings(browser="firefox"))
    assert load_settings(paths).browser == "firefox"
    save_settings(paths, AppSettings(browser="chrome"))  # and back again
    assert load_settings(paths).browser == "chrome"


def test_on_linux_data_lives_in_xdg_data_home(monkeypatch, tmp_path):
    monkeypatch.delenv("STARTUP_FINDER_HOME")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert AppPaths.default().home == tmp_path / ".local" / "share" / "Startup Finder"


def test_xdg_data_home_moves_the_data_folder_on_linux(monkeypatch, tmp_path):
    monkeypatch.delenv("STARTUP_FINDER_HOME")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert AppPaths.default().home == tmp_path / "xdg" / "Startup Finder"


@pytest.mark.skipif(sys.platform == "win32", reason="keyring is not installed on Windows")
def test_a_linux_without_a_keyring_says_what_to_install(monkeypatch, keychain_originals):
    """No Secret Service: the error names the packages to install, not keyring's raw text."""
    import keyring
    from keyring.errors import NoKeyringError

    from app import secretstore

    monkeypatch.setattr(secretstore, "LINUX", True)  # exercise the Linux branch on any OS

    def no_backend(*args, **kwargs):
        raise NoKeyringError("No recommended backend was available.")

    monkeypatch.setattr(keyring, "set_password", no_backend)
    monkeypatch.setattr(keyring, "get_password", no_backend)
    monkeypatch.setattr(keyring, "delete_password", no_backend)
    for name, real in keychain_originals.items():
        monkeypatch.setattr(secretstore, name, real)

    with pytest.raises(ValueError, match="gnome-keyring libsecret-1-0"):
        secretstore.protect("gsk_x", "groq_api_key")
    with pytest.raises(ValueError, match="gnome-keyring"):
        secretstore.unprotect("keychain", "groq_api_key")
    assert secretstore.protect("", "groq_api_key") == ""  # saving without a keyring still works


@pytest.mark.skipif(sys.platform == "win32", reason="keyring is not installed on Windows")
def test_a_locked_or_broken_keyring_says_so_instead_of_crashing(monkeypatch, keychain_originals):
    """keyring 25 raises KeyringLocked and InitError, not NoKeyringError. settings.py
    catches only OSError and ValueError, so both must arrive as ValueError -- and a
    delete that did not happen must not read as if it had."""
    import keyring
    from keyring.errors import InitError, KeyringLocked

    from app import secretstore

    monkeypatch.setattr(secretstore, "LINUX", True)
    for name, real in keychain_originals.items():
        monkeypatch.setattr(secretstore, name, real)

    def locked(*args, **kwargs):
        raise KeyringLocked("The keyring is locked")

    monkeypatch.setattr(keyring, "set_password", locked)
    monkeypatch.setattr(keyring, "get_password", locked)
    monkeypatch.setattr(keyring, "delete_password", locked)
    with pytest.raises(ValueError, match="locked"):
        secretstore.protect("gsk_x", "groq_api_key")
    with pytest.raises(ValueError, match="locked"):
        secretstore.unprotect("keychain", "groq_api_key")
    with pytest.raises(ValueError, match="locked"):
        secretstore.protect("", "groq_api_key")  # a failed delete must stay visible

    def broken(*args, **kwargs):
        raise InitError("cannot initialize the backend")

    monkeypatch.setattr(keyring, "set_password", broken)
    with pytest.raises(ValueError, match="could not be used"):
        secretstore.protect("gsk_x", "groq_api_key")


@pytest.mark.skipif(sys.platform == "win32", reason="keyring is not installed on Windows")
def test_saving_while_the_keyring_is_unreadable_keeps_the_stored_key(
    paths, monkeypatch, memory_keychain, keychain_originals
):
    """A read that failed is not a delete: with the keyring unreadable at load
    time, a later save must keep the stored pointer and the key itself."""
    import keyring
    from keyring.errors import KeyringLocked

    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    monkeypatch.setattr(secretstore, "LINUX", True)
    save_settings(paths, AppSettings(apollo_api_key="ak-real"))
    assert load_settings(paths).apollo_api_key == "ak-real"

    def locked(*args, **kwargs):
        raise KeyringLocked("The keyring is locked")

    monkeypatch.setattr(keyring, "get_password", locked)
    monkeypatch.setattr(secretstore, "_keychain_get", keychain_originals["_keychain_get"])
    loaded = load_settings(paths)
    assert loaded.apollo_api_key == ""  # the UI sees an empty field...
    save_settings(paths, loaded)  # ...and a save must not wipe the real key
    assert memory_keychain.get("apollo_api_key") == "ak-real"
    assert (
        json.loads(paths.settings_file.read_text(encoding="utf-8"))["apollo_api_key_protected"]
        == "keychain"
    )

    monkeypatch.setattr(secretstore, "_keychain_get", memory_keychain.get)
    assert load_settings(paths).apollo_api_key == "ak-real"  # still there afterwards


def test_a_secret_from_another_computer_stays_replaceable(paths, monkeypatch):
    """Only keyring pointers are preserved: an unreadable foreign blob can still be replaced."""
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    paths.settings_file.write_text(
        json.dumps({"apollo_api_key_protected": "AQAAANCMnd8B"}), encoding="utf-8"
    )
    assert load_settings(paths).apollo_api_key == ""
    save_settings(paths, AppSettings())
    assert (
        json.loads(paths.settings_file.read_text(encoding="utf-8"))["apollo_api_key_protected"]
        == ""
    )


def test_a_failed_save_keeps_the_pointer_so_a_later_save_cannot_delete_the_key(
    paths, monkeypatch, memory_keychain
):
    """The unreadable-key map is only updated after the settings file is
    written: a write failure must not let the next save delete a key that the
    failed save already stored in the keyring."""
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    save_settings(paths, AppSettings(apollo_api_key="old-key"))

    def locked(*args, **kwargs):
        raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_get", locked)
    loaded = load_settings(paths)
    assert loaded.apollo_api_key == ""

    real_replace = Path.replace
    fail = {"on": True}

    def flaky_replace(self, target):
        if fail["on"]:
            raise OSError("No space left on device")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", flaky_replace)
    with pytest.raises(OSError):  # the new key reaches the keyring, the file write fails
        save_settings(paths, AppSettings(apollo_api_key="new-key"))
    assert memory_keychain.get("apollo_api_key") == "new-key"

    fail["on"] = False
    save_settings(paths, AppSettings())  # an unrelated save with the field empty
    assert memory_keychain.get("apollo_api_key") == "new-key"
    assert (
        json.loads(paths.settings_file.read_text(encoding="utf-8"))["apollo_api_key_protected"]
        == "keychain"
    )


def test_an_explicit_clear_deletes_a_key_the_load_could_not_read(
    paths, monkeypatch, memory_keychain
):
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    save_settings(paths, AppSettings(apollo_api_key="ak-real"))

    def locked(*args, **kwargs):
        raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_get", locked)
    loaded = load_settings(paths)
    assert loaded.apollo_api_key == ""

    save_settings(paths, loaded, clear={"apollo_api_key"})
    assert memory_keychain.get("apollo_api_key") is None
    assert (
        json.loads(paths.settings_file.read_text(encoding="utf-8"))["apollo_api_key_protected"]
        == ""
    )
    monkeypatch.setattr(secretstore, "_keychain_get", memory_keychain.get)
    assert load_settings(paths).apollo_api_key == ""


def test_a_clear_with_the_keyring_locked_fails_before_touching_the_file(
    paths, monkeypatch, memory_keychain
):
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    save_settings(paths, AppSettings(apollo_api_key="ak-real"))

    def locked(*args, **kwargs):
        raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_get", locked)
    loaded = load_settings(paths)

    def locked_delete(name):
        if name == "apollo_api_key":
            raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_delete", locked_delete)
    before = paths.settings_file.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="locked"):
        save_settings(paths, loaded, clear={"apollo_api_key"})
    assert paths.settings_file.read_text(encoding="utf-8") == before
    assert memory_keychain.get("apollo_api_key") == "ak-real"


def test_kept_secrets_names_the_keys_a_failed_read_left_stored(paths, monkeypatch, memory_keychain):
    from app import secretstore
    from app.settings import kept_secrets

    monkeypatch.setattr(secretstore, "WINDOWS", False)
    assert kept_secrets(paths) == set()
    save_settings(paths, AppSettings(apollo_api_key="ak-real"))

    def locked(*args, **kwargs):
        raise ValueError("The desktop keyring is locked")

    monkeypatch.setattr(secretstore, "_keychain_get", locked)
    load_settings(paths)
    assert kept_secrets(paths) == {"apollo_api_key"}
    monkeypatch.setattr(secretstore, "_keychain_get", memory_keychain.get)
    load_settings(paths)
    assert kept_secrets(paths) == set()


def test_a_plain_save_of_empty_fields_never_touches_the_keyring(paths, monkeypatch):
    """An empty field with nothing recorded writes "" without a keyring call,
    so a plain save cannot fail while the keyring is locked; a credential the
    file records is still deleted by an empty save."""
    from app import secretstore

    monkeypatch.setattr(secretstore, "WINDOWS", False)

    def no_keyring(*args, **kwargs):
        raise AssertionError("the keyring must not be touched")

    monkeypatch.setattr(secretstore, "_keychain_delete", no_keyring)
    monkeypatch.setattr(secretstore, "_keychain_set", no_keyring)
    save_settings(paths, AppSettings())  # first save: nothing is stored yet
    save_settings(paths, AppSettings(retries=4))  # still nothing recorded
    saved = json.loads(paths.settings_file.read_text(encoding="utf-8"))
    assert saved["apollo_api_key_protected"] == "" and saved["retries"] == 4

    deleted: list[str] = []
    monkeypatch.setattr(secretstore, "_keychain_delete", deleted.append)
    paths.settings_file.write_text(
        json.dumps({"apollo_api_key_protected": "keychain"}), encoding="utf-8"
    )
    save_settings(paths, AppSettings())  # a recorded credential is deleted
    assert deleted == ["apollo_api_key"]
