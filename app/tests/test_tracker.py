from datetime import date

import pytest

from app.tracker import FOLLOW_UP_DAYS, Tracker

SENT = date(2026, 12, 20)


@pytest.fixture
def tracker(tmp_path):
    tracker = Tracker(tmp_path / "data" / "tracker.db")
    tracker.mark("Asha@quill.io", "quill.io", "Quill", "sent", SENT)
    return tracker


def test_a_sent_email_keeps_its_date_company_and_address(tracker, tmp_path):
    again = Tracker(tmp_path / "data" / "tracker.db")  # as after closing the app
    row = again.get("asha@QUILL.io")
    assert row is not None
    assert (row.company, row.domain, row.email) == ("Quill", "quill.io", "asha@quill.io")
    assert (row.sent_on, row.status) == ("2026-12-20", "sent")


def test_a_follow_up_is_due_after_five_days_not_before(tracker):
    row = tracker.get("asha@quill.io")
    assert FOLLOW_UP_DAYS == 5
    assert row.due(date(2026, 12, 24)) is False
    assert row.due(date(2026, 12, 25)) is True


@pytest.mark.parametrize("status", ["replied", "interview", "rejected"])
def test_an_answer_ends_the_follow_up_and_keeps_the_sent_date(tracker, status):
    tracker.mark("asha@quill.io", "quill.io", "Quill", status, date(2026, 12, 27))
    row = tracker.get("asha@quill.io")
    assert (row.status, row.sent_on) == (status, "2026-12-20")
    assert row.due(date(2026, 12, 28)) is False


def test_a_follow_up_is_sent_once(tracker):
    tracker.followed_up("asha@quill.io", date(2026, 12, 26))
    row = tracker.get("asha@quill.io")
    assert row.followed_up_on == "2026-12-26"
    assert row.due(date(2027, 2, 1)) is False


def test_an_unknown_status_is_refused(tracker):
    with pytest.raises(ValueError):
        tracker.mark("asha@quill.io", "quill.io", "Quill", "ghosted", SENT)


def test_marking_sent_by_mistake_can_be_undone(tracker):
    assert tracker.domains() == {"quill.io"}
    tracker.remove("ASHA@quill.io")
    assert tracker.get("asha@quill.io") is None and tracker.domains() == set()
