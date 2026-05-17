import asyncio
import logging
import sys
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Optional

import typer

from src.app.async_task_executor import AsyncTaskExecutor
from src.app.task_handlers import (
    ConsoleTaskHandler,
    HighPriorityTaskHandler,
)
from src.app.task_management_system import TaskManagementSystem
from src.contracts.task import Task
from src.contracts.task_handler import AsyncTaskHandler
from src.task_sources.generator_data.data_lists import (
    completion_date_list,
    creation_date_list,
    description_list,
    name_list,
)
from src.task_sources.sources_list import SOURCES

app = typer.Typer(no_args_is_help=True)
logger = logging.getLogger("task_management")


@app.command("plugins")
def plugins_list() -> None:
    typer.echo("Available plugins:")
    for name in sorted(SOURCES):
        typer.echo(name)


def _build_sources(stdin: bool, generator: bool, jsonl: Path | None) -> list[Any]:
    sources: list[Any] = []
    if stdin:
        sources.append(SOURCES["stdin"]())
    if generator:
        sources.append(
            SOURCES["generator"](
                name_list, description_list, creation_date_list, completion_date_list
            )
        )
    if jsonl:
        sources.append(SOURCES["json"](jsonl))
    return sources


@app.command("read")
def read(
    stdin: bool = typer.Option(False, "--stdin", help="Read messages from stdin"),
    generator: bool = typer.Option(False, "--gen", help="Generate tasks"),
    jsonl: Optional[Path] = typer.Option(
        None,
        "--jsonl",
        help="Read messages from stdin",
        exists=True,
        dir_okay=False,
        readable=True,
    ),
    priority: Optional[int] = typer.Option(
        None,
        "--priority",
        help="Filter tasks by priority (1-5)",
        min=1,
        max=5,
    ),
    completed: Optional[int] = typer.Option(
        None,
        "--completed",
        help="Filter tasks by completion status: 1 completed, 0 not completed",
        min=0,
        max=1,
    ),
):
    raw_sources = _build_sources(stdin, generator, jsonl)
    inbox = TaskManagementSystem(raw_sources)
    numbers = 0
    if priority is not None:
        iterator = inbox.iter_tasks_by_priority(priority)
    elif completed is not None:
        status = "Completed" if completed == 1 else "Not Completed"
        iterator = inbox.iter_completed_tasks(status)
    else:
        iterator = inbox.iter_tasks()

    numbers = 0
    for task in iterator:
        numbers += 1
        typer.echo(str(task))

    if numbers == 0:
        typer.echo("No tasks match the specified filters.")
    else:
        typer.echo(f"\nTotal: {numbers}")


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _build_handlers(
    *,
    urgent: bool,
) -> list[AsyncTaskHandler]:
    handlers: list[AsyncTaskHandler] = []
    stream_lock = threading.Lock()
    if urgent:
        handlers.append(HighPriorityTaskHandler(sys.stdout, stream_lock=stream_lock))
    handlers.append(ConsoleTaskHandler(sys.stdout, stream_lock=stream_lock))
    return handlers


async def _process_async(
    *,
    tasks: Iterable[Task],
    handlers: list[AsyncTaskHandler],
    workers: int,
) -> tuple[int, int, int]:
    async with AsyncTaskExecutor(handlers, workers=workers, logger_=logger) as executor:
        submitted = await executor.submit_many(tasks)
        await executor.join()
        return submitted, executor.processed_count, executor.failed_count


def _load_tasks(sources: list[Any]) -> list[Task]:
    tasks: list[Task] = []
    for source in sources:
        tasks.extend(source.get_tasks())
    return tasks


@app.command("process")
def process(
    stdin: bool = typer.Option(False, "--stdin", help="Read messages from stdin"),
    generator: bool = typer.Option(False, "--gen", help="Generate tasks"),
    jsonl: Optional[Path] = typer.Option(
        None,
        "--jsonl",
        help="Read messages from a JSONL file",
        exists=True,
        dir_okay=False,
        readable=True,
    ),
    workers: int = typer.Option(
        2,
        "--workers",
        help="Number of asynchronous workers",
        min=1,
    ),
    urgent: bool = typer.Option(
        False,
        "--urgent",
        help="Handle priority 1-2 tasks with a dedicated handler",
    ),
    verbose: bool = typer.Option(False, "--verbose", help="Enable debug logging"),
) -> None:
    _configure_logging(verbose)
    sources = _build_sources(stdin, generator, jsonl)
    if not sources:
        typer.echo("No task sources specified.")
        raise typer.Exit(code=1)

    handlers = _build_handlers(urgent=urgent)
    tasks = _load_tasks(sources)
    submitted, processed, failed = asyncio.run(
        _process_async(tasks=tasks, handlers=handlers, workers=workers)
    )
    typer.echo(f"\nSubmitted: {submitted}; processed: {processed}; failed: {failed}")
