import sys
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import TextIO

from src.contracts.exceptions.task_exceptions import InvalidTaskData, TaskError
from src.contracts.task import Task


@dataclass(frozen=True)
class StdinSource:
    """Reads tasks from stdin."""

    stream: TextIO = sys.stdin
    name: str = "stdin"

    def get_tasks(self) -> Iterable[Task]:
        for line_num, line in enumerate(self.stream, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield _parse_and_create(stripped)
            except TaskError as e:
                print(f"Skipping task at line {line_num}: {e}")


def _parse_and_create(line: str) -> Task:
    try:
        fields = [f.strip() for f in line.split(";")]
        title = fields[0]
        desc = fields[1]
        priority_raw = fields[2]
    except IndexError as e:
        raise InvalidTaskData(
            "Task must at least have title, description, priority to be created from stdin"
        ) from e

    try:
        priority = int(priority_raw)
    except ValueError as e:
        raise InvalidTaskData("Priority must be an integer") from e

    try:
        creation_date = _parse_optional_datetime(fields, 3)
        completion_date = _parse_optional_datetime(fields, 4)
    except ValueError as e:
        raise InvalidTaskData("Invalid datetime format") from e

    return Task.create(
        title=title,
        description=desc,
        priority=priority,
        creation_date=creation_date,
        completion_date=completion_date,
    )


def _parse_optional_datetime(fields: list[str], index: int) -> datetime | None:
    if len(fields) <= index or not fields[index]:
        return None
    return datetime.fromisoformat(fields[index])
