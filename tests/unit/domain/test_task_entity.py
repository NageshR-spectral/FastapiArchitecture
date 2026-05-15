"""
Unit tests for the TodoTask domain entity (WS-6).

The domain layer has zero external dependencies, so these tests run in
milliseconds and never touch the filesystem, DB, or network.

What we assert here:
  - `mark_completed()` flips the flag AND bumps `updated_at`.
  - `update(...)` applies ONLY the fields that were passed (partial update
    semantics) and always bumps `updated_at`.
  - Default timestamps are timezone-aware (UTC) — a frequent footgun when
    mixing naive and aware datetimes in Postgres.
  - `id` defaults to a valid UUID4 string.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from src.domain.entities.task import TodoTask


# ---------------------------------------------------------------------------
# Defaults / invariants
# ---------------------------------------------------------------------------
class TestTodoTaskDefaults:
    def test_default_id_is_uuid4_string(self) -> None:
        task = TodoTask(title="write tests")
        # Must be parseable as a UUID and be version 4.
        parsed = uuid.UUID(task.id)
        assert parsed.version == 4

    def test_default_is_completed_is_false(self) -> None:
        task = TodoTask(title="write tests")
        assert task.is_completed is False

    def test_default_timestamps_are_utc_aware(self) -> None:
        task = TodoTask(title="write tests")
        assert task.created_at.tzinfo is not None
        assert task.updated_at.tzinfo is not None
        # We default to UTC — downstream code should not have to guess.
        assert task.created_at.utcoffset() == timedelta(0)
        assert task.updated_at.utcoffset() == timedelta(0)

    def test_optional_fields_default_to_none(self) -> None:
        task = TodoTask(title="x")
        assert task.description is None
        assert task.due_date is None
        assert task.priority is None

    def test_two_instances_get_distinct_ids(self) -> None:
        a = TodoTask(title="a")
        b = TodoTask(title="b")
        assert a.id != b.id


# ---------------------------------------------------------------------------
# mark_completed
# ---------------------------------------------------------------------------
class TestMarkCompleted:
    def test_mark_completed_sets_flag_true(self) -> None:
        task = TodoTask(title="finish PR")
        assert task.is_completed is False
        task.mark_completed()
        assert task.is_completed is True

    def test_mark_completed_bumps_updated_at(self) -> None:
        task = TodoTask(title="finish PR")
        original = task.updated_at
        # Small sleep — dataclass field factory is called once at init, so the
        # new timestamp must be strictly greater. 1ms is enough on every OS.
        time.sleep(0.001)
        task.mark_completed()
        assert task.updated_at > original

    def test_mark_completed_is_idempotent_on_flag(self) -> None:
        task = TodoTask(title="x", is_completed=True)
        task.mark_completed()
        assert task.is_completed is True


# ---------------------------------------------------------------------------
# update(...) — partial-update semantics
# ---------------------------------------------------------------------------
class TestPartialUpdate:
    def test_update_applies_only_provided_title(self) -> None:
        task = TodoTask(title="old", description="keep me", priority=3)
        task.update(title="new")
        assert task.title == "new"
        assert task.description == "keep me"
        assert task.priority == 3

    def test_update_applies_multiple_fields(self) -> None:
        task = TodoTask(title="t")
        due = datetime(2030, 1, 1, tzinfo=timezone.utc)
        task.update(description="d", due_date=due, priority=1, is_completed=True)
        assert task.description == "d"
        assert task.due_date == due
        assert task.priority == 1
        assert task.is_completed is True

    def test_update_with_no_args_still_bumps_updated_at(self) -> None:
        task = TodoTask(title="t")
        before = task.updated_at
        time.sleep(0.001)
        task.update()
        assert task.updated_at > before

    def test_update_is_completed_flag_can_go_either_way(self) -> None:
        task = TodoTask(title="t", is_completed=True)
        task.update(is_completed=False)
        assert task.is_completed is False

    @pytest.mark.parametrize("priority", [1, 5, 10])
    def test_update_accepts_various_priorities(self, priority: int) -> None:
        task = TodoTask(title="t")
        task.update(priority=priority)
        assert task.priority == priority
