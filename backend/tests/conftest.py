import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(search_mode="demo", _env_file=None))) as client:
        yield client
