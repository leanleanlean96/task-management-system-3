import asyncio
import logging
from collections.abc import Iterable, Sequence

from src.contracts.task import Task
from src.contracts.task_handler import AsyncTaskHandler
from src.contracts.task_source import TaskSource

logger = logging.getLogger(__name__)


class AsyncTaskExecutor:
    """Async executor for queued tasks."""

    def __init__(
        self,
        handlers: Sequence[AsyncTaskHandler],
        *,
        workers: int = 2,
        queue_maxsize: int = 0,
        logger_: logging.Logger | None = None,
    ) -> None:
        if workers < 1:
            raise ValueError("workers must be greater than 0")
        if not handlers:
            raise ValueError("at least one handler is required")

        self.handlers = list(handlers)
        for handler in self.handlers:
            if not isinstance(handler, AsyncTaskHandler):
                raise TypeError("handler must implement AsyncTaskHandler")

        self.workers = workers
        self.queue: asyncio.Queue[Task | None] = asyncio.Queue(maxsize=queue_maxsize)
        self.logger = logger_ or logger
        self._worker_tasks: list[asyncio.Task[None]] = []
        self._processed_count = 0
        self._failed_count = 0

    @property
    def processed_count(self) -> int:
        """Count of processed tasks."""

        return self._processed_count

    @property
    def failed_count(self) -> int:
        """Count of failed task handlers."""

        return self._failed_count

    async def __aenter__(self) -> "AsyncTaskExecutor":
        for handler in self.handlers:
            await handler.__aenter__()
        self.logger.info("Async task executor initialized with %s workers", self.workers)
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.stop()
        for handler in reversed(self.handlers):
            await handler.__aexit__(exc_type, exc, traceback)
        self.logger.info(
            "Async task executor stopped: processed=%s failed=%s",
            self.processed_count,
            self.failed_count,
        )

    async def submit(self, task: Task) -> None:
        """Submit task to queue."""

        self._ensure_started()
        await self.queue.put(task)

    async def submit_many(self, tasks: Iterable[Task]) -> int:
        """Submit many tasks to queue."""

        submitted = 0
        for task in tasks:
            await self.submit(task)
            submitted += 1
        return submitted

    async def submit_from_sources(self, sources: Sequence[TaskSource]) -> int:
        """Submit tasks from sources."""

        submitted = 0
        for source in sources:
            tasks = list(source.get_tasks())
            submitted += await self.submit_many(tasks)
        return submitted

    async def join(self) -> None:
        """Wait for queue completion."""

        await self.queue.join()

    async def stop(self) -> None:
        """Stop executor workers."""

        if not self._worker_tasks:
            return

        await self.join()
        for _ in self._worker_tasks:
            await self.queue.put(None)
        await asyncio.gather(*self._worker_tasks)
        self._worker_tasks.clear()

    def _ensure_started(self) -> None:
        if self._worker_tasks:
            return

        self._worker_tasks = [
            asyncio.create_task(self._worker(index), name=f"task-worker-{index}")
            for index in range(self.workers)
        ]
        self.logger.info("Async task executor started with %s workers", self.workers)

    async def _worker(self, worker_id: int) -> None:
        while True:
            task = await self.queue.get()
            try:
                if task is None:
                    return
                await self._process(task)
            finally:
                self.queue.task_done()

    async def _process(self, task: Task) -> None:
        handled = False
        succeeded = False
        for handler in self.handlers:
            if not handler.can_handle(task):
                continue

            handled = True
            try:
                await handler.handle(task)
                succeeded = True
            except Exception:
                self._failed_count += 1
                self.logger.exception(
                    "Handler %s failed for task %s", handler.name, task.short_id
                )

        if not handled:
            self.logger.warning("No handler found for task %s", task.short_id)
        elif succeeded:
            self._processed_count += 1
