import asyncio
from datetime import datetime, timezone
from types import TracebackType

from src.app.async_task_executor import AsyncTaskExecutor
from src.contracts.task import Task


def make_task(title: str = "Async task", priority: int = 3) -> Task:
    return Task.create(
        title=title,
        description="Processed asynchronously",
        priority=priority,
        creation_date=datetime.now(timezone.utc),
    )


class RecordingHandler:
    name = "recording"

    def __init__(self) -> None:
        self.entered = False
        self.exited = False
        self.tasks: list[str] = []

    async def __aenter__(self) -> "RecordingHandler":
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.exited = True

    def can_handle(self, task: Task) -> bool:
        return True

    async def handle(self, task: Task) -> None:
        await asyncio.sleep(0)
        self.tasks.append(task.title)


class FailingHandler(RecordingHandler):
    name = "failing"

    async def handle(self, task: Task) -> None:
        raise RuntimeError("handler failed")


class DummySource:
    name = "dummy"

    def __init__(self, tasks: list[Task]) -> None:
        self.tasks = tasks

    def get_tasks(self) -> list[Task]:
        return self.tasks


def test_executor_processes_tasks_with_context_manager():
    async def scenario() -> None:
        handler = RecordingHandler()
        async with AsyncTaskExecutor([handler], workers=2) as executor:
            await executor.submit(make_task("one"))
            await executor.submit(make_task("two"))
            await executor.join()

        assert handler.entered is True
        assert handler.exited is True
        assert handler.tasks == ["one", "two"]
        assert executor.processed_count == 2
        assert executor.failed_count == 0

    asyncio.run(scenario())


def test_executor_loads_sync_sources_outside_event_loop():
    async def scenario() -> None:
        handler = RecordingHandler()
        source = DummySource([make_task("from source")])
        async with AsyncTaskExecutor([handler]) as executor:
            submitted = await executor.submit_from_sources([source])
            await executor.join()

        assert submitted == 1
        assert handler.tasks == ["from source"]

    asyncio.run(scenario())


def test_executor_logs_handler_errors_and_continues(caplog):
    async def scenario() -> None:
        handler = FailingHandler()
        async with AsyncTaskExecutor([handler]) as executor:
            await executor.submit(make_task("broken"))
            await executor.join()

        assert executor.processed_count == 0
        assert executor.failed_count == 1

    asyncio.run(scenario())
    assert "Handler failing failed" in caplog.text
