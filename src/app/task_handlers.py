import asyncio
import queue
import threading
from types import TracebackType
from typing import Self, TextIO

from src.contracts.task import Task
from src.contracts.task_handler import AsyncTaskHandler

_STOP_WRITER = object()


class BaseAsyncTaskHandler:
    """Base async task handler."""

    name = "base"

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class QueuedTextWriterHandler(BaseAsyncTaskHandler):
    """Queued text writer handler."""

    def __init__(
        self, stream: TextIO, stream_lock: threading.Lock | None = None
    ) -> None:
        self.stream = stream
        self.stream_lock = stream_lock or threading.Lock()
        self._messages: queue.SimpleQueue[str | object] = queue.SimpleQueue()
        self._writer_thread: threading.Thread | None = None

    async def __aenter__(self) -> Self:
        self._writer_thread = threading.Thread(
            target=self._writer_loop,
            name=f"{self.name}-writer",
            daemon=False,
        )
        self._writer_thread.start()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._messages.put(_STOP_WRITER)
        if self._writer_thread is not None:
            self._writer_thread.join()
            self._writer_thread = None

    def _enqueue(self, message: str) -> None:
        self._messages.put(message)

    def _writer_loop(self) -> None:
        while True:
            message = self._messages.get()
            if message is _STOP_WRITER:
                return
            with self.stream_lock:
                self.stream.write(str(message))
                self.stream.flush()


class ConsoleTaskHandler(QueuedTextWriterHandler):
    """Console task handler."""

    name = "console"

    def can_handle(self, task: Task) -> bool:
        return True

    async def handle(self, task: Task) -> None:
        self._enqueue(f"{task}\n")
        await asyncio.sleep(0)


class HighPriorityTaskHandler(QueuedTextWriterHandler):
    """High priority task handler."""

    name = "high-priority"

    def __init__(
        self,
        stream: TextIO,
        *,
        max_priority: int = 2,
        stream_lock: threading.Lock | None = None,
    ) -> None:
        super().__init__(stream, stream_lock=stream_lock)
        self.max_priority = max_priority

    def can_handle(self, task: Task) -> bool:
        return task.priority <= self.max_priority

    async def handle(self, task: Task) -> None:
        message = f"[urgent] {task.short_id}: {task.title} (priority {task.priority})\n"
        self._enqueue(message)
        await asyncio.sleep(0)
