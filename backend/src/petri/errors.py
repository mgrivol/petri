"""Failures the interface can explain. `code` is stable; `message` is for people."""


class PetriError(Exception):
    status = 400

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class NotFound(PetriError):
    status = 404


class Conflict(PetriError):
    """The request is based on state that is no longer current."""

    status = 409


class Invalid(PetriError):
    status = 422
