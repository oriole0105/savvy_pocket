from pathlib import Path
from typing import Any
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SAVVY_", env_file=".env", extra="ignore")

    db_path: Path = Path.home() / ".hermes" / "savvy_pocket.db"
    profile: str | None = None
    host: str = "127.0.0.1"
    port: int = 8765
    default_currency: str = "TWD"
    default_account: str = "現金"
    seeds_path: Path = Path(__file__).parent.parent / "seeds" / "default_categories.yaml"

    @model_validator(mode="before")
    @classmethod
    def derive_profile_db_path(cls, data: Any):
        if not isinstance(data, dict):
            return data
        profile = data.get("profile")
        has_explicit_db_path = data.get("db_path") is not None
        if profile and not has_explicit_db_path:
            data["db_path"] = Path.home() / ".hermes" / f"savvy_pocket_{profile}.db"
        return data

    @model_validator(mode="after")
    def expand_paths(self):
        self.db_path = self.db_path.expanduser()
        self.seeds_path = self.seeds_path.expanduser()
        return self


settings = Settings()
