import pytest

from src.contracts.exceptions.task_exceptions import InvalidTaskFieldValue
from src.contracts.task import Task


def test_task_rejects_priority_outside_range():
    with pytest.raises(InvalidTaskFieldValue, match="integer between 1 and 5"):
        Task.create(title="Invalid priority", priority=99)


def test_task_allows_empty_description():
    task = Task.create(title="No description")

    assert task.description == ""
