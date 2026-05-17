from types import TracebackType
from typing import Protocol, runtime_checkable

from src.contracts.task import Task


@runtime_checkable
class AsyncTaskHandler(Protocol):
    """Async task handler protocol."""

    name: str

    async def __aenter__(self) -> "AsyncTaskHandler": ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def can_handle(self, task: Task) -> bool: ...

    async def handle(self, task: Task) -> None: ...
