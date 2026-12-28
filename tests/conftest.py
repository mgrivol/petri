import io
import os
import sqlite3
from pathlib import Path

# Before Qt starts, so that the tests never open windows on the screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from drawn_plate import draw_plate

from petri.config import Settings
from petri.domain.geometry import Ellipse
from petri.gui.photographs import Library

IMAGES = Path(__file__).parent / "fixtures" / "images"
OUTLINE = Ellipse(60, 40, 50, 38, 0)


@pytest.fixture
def settings(tmp_path):
    return Settings(tmp_path / "données petri")


@pytest.fixture
def library(settings):
    return Library(settings)


@pytest.fixture
def open_photograph(library):
    def open_photograph(name="orientation_none.jpg"):
        return library.open(library.add(IMAGES / name))

    return open_photograph


@pytest.fixture
def photograph(open_photograph):
    return open_photograph()


@pytest.fixture
def draft(photograph):
    """A photograph with a confirmed outline and an empty count."""
    photograph.set_outline(OUTLINE)
    photograph.start_counting()
    return photograph


def finish(settings, photograph, status="reviewed"):
    """Finish a count as the former web interface did, which petri no longer can."""
    connection = sqlite3.connect(settings.workspace / "petri.sqlite3")
    with connection:
        connection.execute(
            """UPDATE revisions SET status = ?, save_sequence = save_sequence + 1,
                      reviewed_at = updated_at WHERE id = ?""",
            (status, photograph.revision.row["id"]),
        )
    connection.close()
    photograph.reload()


@pytest.fixture(scope="session")
def plate_png():
    """Drawn once, as that takes a while."""
    png = io.BytesIO()
    draw_plate().save(png, "PNG")
    return png.getvalue()


@pytest.fixture
def plate_file(tmp_path, plate_png):
    """A drawn plate with six colonies, of which two touch."""
    path = tmp_path / "plate.png"
    path.write_bytes(plate_png)
    return path
