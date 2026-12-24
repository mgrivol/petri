import re
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Request, UploadFile
from fastapi.responses import FileResponse, Response

from petri import __version__
from petri.api import schemas
from petri.domain.corrections import Correction
from petri.domain.geometry import Ellipse
from petri.errors import Conflict
from petri.imaging.images import open_oriented
from petri.reporting.annotate import annotated_png
from petri.storage.images import ImageStore, Variant
from petri.storage.repository import Receipt, Repository, Revision, new_id


def _repository(request: Request) -> Repository:
    return request.app.state.repository


def _images(request: Request) -> ImageStore:
    return request.app.state.images


Repo = Annotated[Repository, Depends(_repository)]
Images = Annotated[ImageStore, Depends(_images)]

router = APIRouter(
    prefix="/api",
    responses={code: {"model": schemas.Problem} for code in (404, 409, 422)},
)


def _summary(revision: Revision) -> dict:
    row = revision.row
    counts = asdict(revision.state.counts)
    final = counts["current"] if row["status"] == "reviewed" else None
    return {**dict(row), "counts": {**counts, "final_count": final}}


def _revision(revision: Revision) -> schemas.Revision:
    return schemas.Revision(
        **{
            **_summary(revision),
            "roi": {"type": "ellipse", **asdict(revision.roi)},
            "starting_markers": [asdict(marker) for marker in revision.starting],
            "corrections": [asdict(op) for op in revision.corrections],
        }
    )


def _plate(repo: Repository, images: ImageStore, plate_id: str) -> schemas.Plate:
    row, latest = repo.plate(plate_id)
    return _plate_view(images, row, latest)


def _plate_view(images: ImageStore, row, latest: Revision | None) -> schemas.Plate:
    return schemas.Plate(
        **dict(row),
        image_available=images.available(row["file_ref"]),
        latest_revision=_summary(latest) if latest else None,
    )


@router.get("/health")
def health() -> schemas.Health:
    return schemas.Health(app="petri", version=__version__)


@router.get("/projects")
def list_projects(repo: Repo) -> list[schemas.Project]:
    return [schemas.Project(**dict(row)) for row in repo.projects()]


@router.post("/projects", status_code=201)
def create_project(body: schemas.CreateProject, repo: Repo) -> schemas.Project:
    return schemas.Project(**dict(repo.create_project(body.name)), plate_count=0)


@router.get("/projects/{project_id}/plates")
def list_plates(project_id: str, repo: Repo, images: Images) -> list[schemas.Plate]:
    return [_plate_view(images, row, latest) for row, latest in repo.plates(project_id)]


@router.post("/projects/{project_id}/plates", status_code=201)
def import_plate(
    project_id: str, file: UploadFile, repo: Repo, images: Images
) -> schemas.Plate:
    """Import one photograph. The interface sends one request per file."""
    repo.require_project(project_id)
    plate_id = new_id()
    filename = re.split(r"[\\/]", file.filename or "")[-1].strip()[:200] or "photograph"
    stored = images.add(plate_id, file.file)
    try:
        repo.add_plate(plate_id, project_id, filename, stored)
    except BaseException:
        images.discard(plate_id, stored.file_ref)
        raise
    return _plate(repo, images, plate_id)


@router.patch("/plates/{plate_id}")
def update_plate(
    plate_id: str, body: schemas.UpdatePlate, repo: Repo, images: Images
) -> schemas.Plate:
    repo.update_plate(plate_id, body.label, body.notes)
    return _plate(repo, images, plate_id)


@router.get("/plates/{plate_id}/image/{variant}", response_class=FileResponse)
def plate_image(
    plate_id: str, variant: Variant, repo: Repo, images: Images
) -> FileResponse:
    row, _ = repo.plate(plate_id)
    path = images.derived(plate_id, row["file_ref"], row["sha256"], variant)
    # A plate's pixels never change, so its images can be cached indefinitely.
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.get("/plates/{plate_id}/revisions")
def list_revisions(plate_id: str, repo: Repo) -> list[schemas.RevisionSummary]:
    return [
        schemas.RevisionSummary(**_summary(item)) for item in repo.revisions(plate_id)
    ]


@router.post("/plates/{plate_id}/revisions", status_code=201)
def create_revision(
    plate_id: str, body: schemas.CreateRevision, repo: Repo
) -> schemas.Revision:
    roi = Ellipse(**body.roi.model_dump(exclude={"type"}))
    return _saved(repo, repo.create_revision(body.request_id, plate_id, roi))


@router.get("/revisions/{revision_id}")
def get_revision(revision_id: str, repo: Repo) -> schemas.Revision:
    return _revision(repo.revision(revision_id))


@router.get(
    "/revisions/{revision_id}/annotated.png",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
)
def annotated_image(
    revision_id: str, sequence: int, repo: Repo, images: Images
) -> Response:
    """The full photograph with the outline and markers of one saved version."""
    plate, revision = repo.snapshot(revision_id, sequence)
    if revision.row["status"] == "unstarted":
        raise Conflict("wrong_status", "There is no count to export yet.")
    original = images.verified_original(plate["file_ref"], plate["sha256"])
    return Response(
        annotated_png(open_oriented(original), revision),
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/revisions/{revision_id}/correct", status_code=201)
def correct_revision(
    revision_id: str, body: schemas.CorrectRevision, repo: Repo
) -> schemas.Revision:
    return _saved(repo, repo.correct_revision(body.request_id, revision_id))


@router.post("/revisions/{revision_id}/start-manual")
def start_manual(
    revision_id: str, body: schemas.StartManual, repo: Repo
) -> schemas.Revision:
    return _saved(
        repo, repo.start_manual(body.request_id, revision_id, body.expected_sequence)
    )


@router.post("/revisions/{revision_id}/edits")
def save_edits(
    revision_id: str, body: schemas.SaveEdits, repo: Repo
) -> schemas.SaveReceipt:
    append = [Correction(**op.model_dump()) for op in body.append]
    receipt = repo.save_edits(
        body.request_id, revision_id, body.expected_sequence, body.keep, append
    )
    return schemas.SaveReceipt(**asdict(receipt))


@router.post("/revisions/{revision_id}/complete")
def complete_revision(
    revision_id: str, body: schemas.Complete, repo: Repo
) -> schemas.Revision:
    return _saved(
        repo,
        repo.complete(
            body.request_id, revision_id, body.expected_sequence, body.confirm_zero
        ),
    )


@router.post("/revisions/{revision_id}/unreviewable")
def mark_unreviewable(
    revision_id: str, body: schemas.MarkUnreviewable, repo: Repo
) -> schemas.Revision:
    return _saved(
        repo,
        repo.mark_unreviewable(
            body.request_id, revision_id, body.expected_sequence, body.reason
        ),
    )


def _saved(repo: Repository, receipt: Receipt) -> schemas.Revision:
    return _revision(repo.revision(receipt.revision_id))
