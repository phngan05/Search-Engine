from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore")
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_index: str = "papers-v1"
    request_timeout: float = Field(default=10, gt=0)
    search_mode: Literal["elasticsearch", "demo"] = "elasticsearch"
    cors_origins: str = "http://localhost:3000"
    demo_data_path: Path = Path(__file__).resolve().parents[3] / "data" / "sample.jsonl"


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
