import uuid

from typer.testing import CliRunner

from src.cli import _build_sources, app
from src.task_sources.task_generator import TaskGenerator

runner = CliRunner()


def test_read_help():
    result = runner.invoke(app, ["read", "--help"])
    assert result.exit_code == 0


def test_plugins():
    result = runner.invoke(app, ["plugins"])
    assert result.exit_code == 0


def test_process_help():
    result = runner.invoke(app, ["process", "--help"])
    assert result.exit_code == 0


def test_read_completed_zero_filters_not_completed(tmp_path):
    todo_id = str(uuid.uuid4())
    done_id = str(uuid.uuid4())
    jsonl = tmp_path / "tasks.jsonl"
    jsonl.write_text(
        "\n".join(
            [
                f'{{"id": "{todo_id}", "title": "todo title", "description": "Desc", "priority": 3, "creation_date": "2026-03-23T10:00:00", "completion_date": null}}',
                f'{{"id": "{done_id}", "title": "done title", "description": "Desc", "priority": 3, "creation_date": "2026-03-23T10:00:00", "completion_date": "2026-03-24T10:00:00"}}',
            ]
        )
    )

    result = runner.invoke(app, ["read", "--jsonl", str(jsonl), "--completed", "0"])

    assert result.exit_code == 0
    assert "todo title" in result.output
    assert "done title" not in result.output


def test_build_sources_stdin():
    sources = _build_sources(stdin=True, generator=False, jsonl=[])
    assert len(sources) == 1
    assert "stdin" in str(sources[0])


def test_build_sources_generator():
    sources = _build_sources(stdin=False, generator=True, jsonl=[])
    assert len(sources) == 1
    assert isinstance(sources[0], TaskGenerator)


def test_build_sources_both():
    sources = _build_sources(stdin=True, generator=True, jsonl=[])
    assert len(sources) == 2
    assert any(isinstance(s, TaskGenerator) for s in sources)
