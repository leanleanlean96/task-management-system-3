# Task Management Platform

Tasks can be loaded from JSONL files, stdin, or in-memory generators, validated via custom descriptors, lazily filtered without memory duplication, and processed either synchronously for reading or asynchronously through an extensible handler pipeline.

---

## Task structure

```python
class Task:
    id: str                           # UUID string, generated automatically, immutable
    title: str                        # non-empty
    description: str                  # may be empty; defaults to ""
    priority: int                     # integer from 1 to 5
    creation_date: datetime           # ISO 8601; automatically sets to now for new tasks
    completion_date: datetime | None  # None for uncompleted tasks

    short_id: str                     # first 8 chars of id
    is_completed: str                 # "Completed" if completion_date is set, else "Not Completed"
```

Invariants enforced on every construction path:

- `completion_date`, when set, must not precede `creation_date`.
- Identifiers (`id`) are strictly validated as actual UUIDs.
- `priority` must be an integer between 1 and 5.

---

## Input formats

The system can read and merge tasks from 3 different sources. All sources expose a shared `TaskSource` protocol and stream data into a unified task queue.

### 1. JSONL file (`--jsonl PATH`)

One JSON object per line, matching the fields above:

```json
{"id": "c9b1e4a2-3f8a-4b7d-8e1c-5f9a2b8c7d6e", "title": "Scout the dragon's lair", "description": "Map the entrances from the ridge.", "priority": 3, "creation_date": "2026-03-23T20:15:00", "completion_date": null}
```

### 2. Stdin (`--stdin`)

One task per line, `;`-separated:

```text
title;description;priority[;creation_date[;completion_date]]
```

- `title`, `description`, `priority` — required.
- `creation_date`, `completion_date` — optional; leave empty or omit trailing fields.
- Dates are ISO 8601.
- `id` is generated automatically — users don't supply it.

### 3. Generated with built-in command (`--gen`)

Tasks can be dynamically generated with random properties using the built-in `TaskGenerator` class.

---

## Command Line Usage

### Basic Reading (Unified Stream)

Read tasks from a JSONL file:
```bash
poetry run python -m src.main read --jsonl tasks.jsonl
```

Read tasks from stdin:
```bash
poetry run python -m src.main read --stdin
```

### Lazy Filtering

Filter tasks by a specific priority (1-5):
```bash
poetry run python -m src.main read --gen --priority 3
```

Filter tasks by completion status (1 for Completed, 0 for Not Completed):
```bash
poetry run python -m src.main read --jsonl tasks.jsonl --completed 1
```

Show only not completed tasks:

```bash
poetry run python -m src.main read --jsonl tasks.jsonl --completed 0
```

### Asynchronous Processing

The `process` command runs tasks through an asynchronous executor. It uses an
`asyncio.Queue`, worker coroutines, the `AsyncTaskHandler` protocol, async
context managers for handler resources, and centralized logging for handler
errors. Console handlers enqueue output from async handlers and write it from a
dedicated writer thread, so task worker coroutines do not perform blocking
stream writes.

Process generated tasks with two workers:

```bash
poetry run python -m src.main process --gen --workers 2
```

Use a dedicated urgent-task handler for priority 1-2 tasks:

```bash
poetry run python -m src.main process --jsonl data_sources/tasks.jsonl --urgent
```

New handlers are added by implementing `src.contracts.task_handler.AsyncTaskHandler`
and registering the handler in the CLI or in application code.

Handler contract:

```python
class AsyncTaskHandler(Protocol):
    name: str

    async def __aenter__(self) -> "AsyncTaskHandler": ...
    async def __aexit__(self, exc_type, exc, traceback) -> None: ...
    def can_handle(self, task: Task) -> bool: ...
    async def handle(self, task: Task) -> None: ...
```

---

## Examples

### Using filters on generated tasks

Command:

```bash
poetry run python -m src.main read --gen --priority 5
```

Output:

```text
----------------------------------------
Task: Retrieve the stolen relic
short_id: 8387a751
description: Handle the matter discreetly and bring proof of completion to claim the reward.
status: Completed
priority: 5
created at: 2026-03-01 11:00:00
completed at: 2026-03-20 17:00:00
----------------------------------------

Total: 1
```

### Loading from stdin

Command:

```bash
poetry run python -m src.main read --stdin
```
Input:

```text
Retrieve the stolen relic;Recover the temple relic from the bandit camp.;3
Cleanse the cursed well;Descend and destroy the taint.;4;2026-03-20T09:00:00;2026-03-22T17:30:00
```

Output:

```text
----------------------------------------
Task: Retrieve the stolen relic
short_id: 7f3a2b1c
description: Recover the temple relic from the bandit camp.
status: Not Completed
priority: 3
created at: 2026-04-12 13:16:42.367941+00:00
completed at: None
----------------------------------------
----------------------------------------
Task: Cleanse the cursed well
short_id: 4d8e9a01
description: Descend and destroy the taint.
status: Completed
priority: 4
created at: 2026-03-20 09:00:00
completed at: 2026-03-22 17:30:00
----------------------------------------

Total: 2
```

### Error handling

Malformed inputs are skipped with an informative message, and the iterator continues seamlessly to the next task.

```text
;;3
```
→ `Skipping task at line 1: title must not be empty`

```text
Investigate the archive;Check the old records.;2;2026-03-25T10:00:00;2026-03-24T10:00:00
```
→ `Skipping task at line 1: completion_date can't be before creation_date`

```text
Prepare report;Write summary;high
```
→ `Skipping task at line 1: Priority must be an integer`

```json
{"id": "not-a-uuid", "title": "Test", "creation_date": "2026-03-23T10:00:00"}
```
→ `Skipping task at line 1: id must be a valid UUID, got not-a-uuid`

---

## Dependencies
This project uses `poetry` for dependencies management, so you must have it installed.
Install dependencies:

```bash
poetry install
```

Run tests:
```bash
poetry run pytest
```

Run linting and type checks:

```bash
poetry run ruff check .
poetry run mypy src
```

---

## Docker

Build the image:

```bash
docker build -t task-management-platform .
```

Show CLI help:

```bash
docker run --rm task-management-platform
```

Read bundled JSONL tasks:

```bash
docker run --rm task-management-platform read --jsonl data_sources/tasks.jsonl
```

Process tasks asynchronously:

```bash
docker run --rm task-management-platform process --jsonl data_sources/tasks.jsonl --urgent
```
