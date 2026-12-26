import os
from pathlib import Path

# Before Qt starts, so that the tests never open windows on the screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from fastapi.testclient import TestClient

from petri.api import create_app
from petri.config import Settings

IMAGES = Path(__file__).parents[2] / "tests" / "fixtures" / "images"
ROI = {"type": "ellipse", "cx": 60, "cy": 40, "rx": 50, "ry": 38, "angle_deg": 0}


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "données petri", static_dir=tmp_path / "none")


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as client:
        yield client


@pytest.fixture
def project(client):
    return client.post("/api/projects", json={"name": "Demo"}).json()["id"]


@pytest.fixture
def send(client, project):
    def send(name="orientation_none.jpg", content=None):
        content = content if content is not None else (IMAGES / name).read_bytes()
        return client.post(
            f"/api/projects/{project}/plates", files={"file": (name, content)}
        )

    return send


@pytest.fixture
def plate(send):
    return send().json()
