from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

Status = Literal["unstarted", "draft", "reviewed", "unreviewable"]
Source = Literal["manual", "simulated"]
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Notes = Annotated[str, StringConstraints(max_length=5000)]
ClientId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Position = tuple[FiniteFloat, FiniteFloat]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Roi(Request):
    type: Literal["ellipse"]
    cx: FiniteFloat
    cy: FiniteFloat
    rx: FiniteFloat
    ry: FiniteFloat
    angle_deg: FiniteFloat


class Correction(Request):
    id: ClientId
    action: Literal["add", "move", "remove"]
    marker_id: ClientId
    before: Position | None = None
    after: Position | None = None


# Requests


class CreateProject(Request):
    name: Name


class UpdatePlate(Request):
    label: Name | None = None
    notes: Notes | None = None


class CreateRevision(Request):
    request_id: ClientId
    roi: Roi


class CorrectRevision(Request):
    request_id: ClientId


class StartManual(Request):
    request_id: ClientId
    expected_sequence: int


class SaveEdits(Request):
    request_id: ClientId
    expected_sequence: int
    keep: Annotated[
        int, Field(ge=0, description="Applied operations to keep before appending")
    ]
    append: list[Correction]


class Complete(Request):
    request_id: ClientId
    expected_sequence: int
    confirm_zero: bool = False


class MarkUnreviewable(Request):
    request_id: ClientId
    expected_sequence: int
    reason: Notes = ""


# Responses


class Problem(BaseModel):
    code: str
    message: str


class Health(BaseModel):
    app: Literal["petri"]
    version: str


class Project(BaseModel):
    id: str
    name: str
    created_at: str
    plate_count: int


class Marker(BaseModel):
    id: str
    x: float
    y: float


class Counts(BaseModel):
    start: int
    net_added: int
    net_removed: int
    current: int
    final_count: int | None


class RevisionSummary(BaseModel):
    id: str
    parent_revision_id: str | None
    save_sequence: int
    status: Status
    source: Source | None
    counts: Counts
    created_at: str
    updated_at: str
    reviewed_at: str | None


class Revision(RevisionSummary):
    plate_id: str
    roi: Roi
    starting_markers: list[Marker]
    corrections: list[Correction]
    label: str | None
    notes: str | None
    unreviewable_reason: str | None


class SaveReceipt(BaseModel):
    revision_id: str
    save_sequence: int


class Plate(BaseModel):
    id: str
    project_id: str
    label: str
    notes: str
    filename: str
    sha256: str
    exif_orientation: int | None
    width: int
    height: int
    image_available: bool
    latest_revision: RevisionSummary | None
