from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class CMISConfig:
    url: str
    username: str
    password: str
    repository_id: str | None = None
    default_limit: int = 100


    @classmethod
    def from_env(cls) -> "CMISConfig":
        url = os.getenv("CMIS_URL", "").strip()
        username = os.getenv("CMIS_USER", "").strip()
        password = os.getenv("CMIS_PASSWORD", "").strip()
        repository_id = os.getenv("CMIS_REPOSITORY_ID", "").strip() or None

        try:
            default_limit = int(os.getenv("CMIS_DEFAULT_LIMIT", "100"))
        except ValueError:
            default_limit = 100

        if not url:
            raise ValueError("CMIS_URL environment variable is required")
        if not username:
            raise ValueError("CMIS_USER environment variable is required")

        return cls(
            url=url,
            username=username,
            password=password,
            repository_id=repository_id,
            default_limit=max(default_limit, 1),
        )
