"""Transport implementations for Wood Term.

All transports implement the abstract :class:`woodterm.transports.base.Connection`
interface so the UI never has to know what is underneath.
"""

from .base import Connection, ReaderWorker

__all__ = ["Connection", "ReaderWorker"]
