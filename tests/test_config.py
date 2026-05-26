from pathlib import Path

from app.config import Settings


def test_profile_derives_db_path_when_db_path_not_explicit():
    settings = Settings(profile="work", _env_file=None)
    assert settings.db_path == Path.home() / ".hermes" / "savvy_pocket_work.db"


def test_explicit_db_path_wins_over_profile():
    settings = Settings(profile="work", db_path="~/custom.db", _env_file=None)
    assert settings.db_path == Path.home() / "custom.db"
