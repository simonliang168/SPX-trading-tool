from pathlib import Path

import pytest

from iching_risk import journal


@pytest.fixture
def journals(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "JOURNALS_DIR", tmp_path)
    return tmp_path


def test_owners_do_not_share_files(journals: Path):
    journal.upsert("user-a", "2026-11-27", action="加倉", pnl=1.0)
    journal.upsert("user-b", "2026-11-27", action="觀望", pnl=-0.4)
    assert journal.load("user-a")["2026-11-27"]["action"] == "加倉"
    assert journal.load("user-b")["2026-11-27"]["action"] == "觀望"
    files = list(journals.rglob("*.json"))
    assert len(files) == 2


def test_rejects_bad_date(journals: Path):
    with pytest.raises(journal.JournalError):
        journal.upsert("user-a", "../etc/passwd", action="加倉")
    assert list(journals.rglob("*.json")) == []


def test_size_limit(journals: Path, monkeypatch):
    monkeypatch.setattr(journal, "MAX_BYTES", 80)
    journal.upsert("user-a", "2026-11-27", action="觀望", pnl=0.1)
    with pytest.raises(journal.JournalError):
        journal.upsert("user-a", "2026-11-26", action="觀望", pnl=0.1)


def test_cli_owner_isolated_from_web_user(journals: Path):
    journal.upsert(journal.CLI_OWNER, "2026-11-27", action="減倉", stage="cli")
    assert journal.load("user-a") == {}
    assert journal.load(journal.CLI_OWNER, "cli")["2026-11-27"]["action"] == "減倉"


def test_default_dir_is_outside_shipped_data():
    assert journal._default_journals_dir().resolve() != (journal.ROOT / "data" / "journals").resolve()
    assert "data/journals" not in str(journal._default_journals_dir().resolve())


def test_filename_is_not_sha256_of_owner(journals: Path):
    import hashlib

    journal.upsert("user:12345", "2026-11-27", action="觀望")
    guessed = hashlib.sha256(b"user:12345").hexdigest()[:32] + ".json"
    assert not (journals / "dev" / guessed).exists()
    files = list(journals.rglob("*.json"))
    assert len(files) == 1
    assert files[0].name != guessed


def test_unreadable_hmac_key_fails(journals: Path, monkeypatch):
    key = journals / ".hmac-key"
    key.write_bytes(b"stable-key")
    real = Path.read_bytes

    def blocked(self: Path):
        if self.name == ".hmac-key":
            raise OSError("denied")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", blocked)
    with pytest.raises(journal.JournalError, match="金鑰"):
        journal.upsert("user-a", "2026-11-27", action="觀望")


def test_existing_key_is_not_replaced(journals: Path):
    key_path = journals / ".hmac-key"
    key_path.write_bytes(b"A" * 32)
    assert journal._hmac_key() == b"A" * 32
    assert journal._hmac_key() == b"A" * 32
    assert key_path.read_bytes() == b"A" * 32


def test_rejects_dir_under_web(monkeypatch):
    import shutil

    target = journal.WEB_DIR / "_journal_probe"
    monkeypatch.setattr(journal, "JOURNALS_DIR", target)
    try:
        with pytest.raises(journal.JournalError, match="路徑"):
            journal.upsert("user-a", "2026-11-27", action="觀望")
        assert not (target / ".hmac-key").exists()
    finally:
        shutil.rmtree(target, ignore_errors=True)


def test_key_and_journal_modes(journals: Path):
    journal.upsert("user-a", "2026-11-27", action="觀望")
    key = journals / ".hmac-key"
    files = list(journals.rglob("*.json"))
    assert key.stat().st_mode & 0o777 == 0o600
    assert journals.stat().st_mode & 0o777 == 0o700
    assert files[0].stat().st_mode & 0o777 == 0o600
    assert files[0].parent.stat().st_mode & 0o777 == 0o700
