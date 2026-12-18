"""Shared error type for DroidForge."""


class DroidForgeError(Exception):
    """A plain, user-facing error. Printed to stderr with a non-zero exit."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.exit_code = exit_code
