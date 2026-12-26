import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from petri.errors import PetriError
from petri.imaging.images import ImageInfo, write_preview

MAX_BYTES = 200 * 1024 * 1024
CHUNK = 1024 * 1024


@dataclass(frozen=True)
class StoredImage:
    file_ref: str
    sha256: str
    info: ImageInfo


class ImageStore:
    """Untouched originals in the workspace, regenerable previews in the cache."""

    def __init__(self, workspace: Path, cache: Path) -> None:
        self._originals = workspace / "originals"
        self._staging = workspace / "staging"
        self._cache = cache
        for folder in (self._originals, self._staging, self._cache):
            folder.mkdir(parents=True, exist_ok=True)

    def add(self, plate_id: str, stream: BinaryIO) -> StoredImage:
        staged = self._staging / uuid4().hex
        try:
            digest = hashlib.sha256()
            size = 0
            with staged.open("wb") as target:
                while chunk := stream.read(CHUNK):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise PetriError(
                            "file_too_large", "The file is larger than 200 MB."
                        )
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            info = write_preview(staged, self._preview(plate_id))
            file_ref = f"{plate_id}{info.extension}"
            os.replace(staged, self._originals / file_ref)
            return StoredImage(file_ref, digest.hexdigest(), info)
        except BaseException:
            self._clear_cache(plate_id)
            raise
        finally:
            staged.unlink(missing_ok=True)

    def discard(self, plate_id: str, file_ref: str) -> None:
        (self._originals / file_ref).unlink(missing_ok=True)
        self._clear_cache(plate_id)

    def _clear_cache(self, plate_id: str) -> None:
        # Previews are disposable, so failing to remove them is not an error.
        shutil.rmtree(self._cache / plate_id, ignore_errors=True)

    def available(self, file_ref: str) -> bool:
        return (self._originals / file_ref).is_file()

    def preview(self, plate_id: str, file_ref: str, sha256: str) -> Path:
        """Return the preview, rebuilding it from the verified original if needed."""
        self._require(file_ref)
        target = self._preview(plate_id)
        if not target.is_file():
            write_preview(self.verified_original(file_ref, sha256), target)
        return target

    def verified_original(self, file_ref: str, sha256: str) -> Path:
        """Return the original after checking that it is still the imported file."""
        original = self._require(file_ref)
        with original.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != sha256:
                raise PetriError(
                    "image_changed", "The original photograph has been modified."
                )
        return original

    def _require(self, file_ref: str) -> Path:
        original = self._originals / file_ref
        if not original.is_file():
            raise PetriError(
                "image_missing",
                "The original photograph is missing from the workspace.",
            )
        return original

    def _preview(self, plate_id: str) -> Path:
        return self._cache / plate_id / "preview.jpg"
