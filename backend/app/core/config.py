from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or the repo-level .env file."""

    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore")
    # Comma-separated list of cluster nodes, e.g. "http://es01:9200,http://es02:9200".
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_api_key: SecretStr | None = None
    elasticsearch_index: str = "papers-v1"
    request_timeout: float = Field(default=10, gt=0)
    # Extra attempts on another node after a connection error, timeout or 429/502/503/504.
    elasticsearch_max_retries: int = Field(default=2, ge=0)
    search_mode: Literal["elasticsearch", "demo"] = "elasticsearch"
    cors_origins: str = "http://localhost:3000"
    demo_data_path: Path = Path(__file__).resolve().parents[3] / "data" / "sample.jsonl"

    @property
    def elasticsearch_hosts(self) -> list[str]:
        return [url.strip() for url in self.elasticsearch_url.split(",") if url.strip()]


# Display names for codes whose papers carry several categories (the dataset's own
# `category` field already names single-category papers).
CATEGORY_NAMES = {
    "cs.AI": "Artificial Intelligence",
    "cs.CL": "Computation and Language",
    "cs.CV": "Computer Vision",
    "cs.IR": "Information Retrieval",
    "cs.LG": "Machine Learning",
    "cs.DC": "Distributed Computing",
    "quant-ph": "Quantum Physics",
    "astro-ph": "Astrophysics",
    "stat.ML": "Statistical Machine Learning",
    "math.OC": "Optimization and Control",
}
