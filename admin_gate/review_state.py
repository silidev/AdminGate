"""Persistent watermark tracking and summary formatting for AI security reviews."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .audit import AuditEntry


@dataclass(frozen=True)
class ReviewState:
    """Watermark of the last command checked by an external AI."""

    last_reviewed_id: str | None = None
    last_reviewed_timestamp: str | None = None
    last_reviewed_at: str | None = None


@dataclass(frozen=True)
class ReviewSummary:
    """Accumulated unreviewed-command metrics for the UI banner."""

    count: int
    total_bytes: int
    oldest_timestamp: str | None
    age_seconds: int | None
    last_reviewed_at: str | None


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


def _seconds_between(start_ts: str | None, now: datetime) -> int | None:
    parsed = _parse_iso(start_ts)
    if parsed is None:
        return None
    ref = now
    if parsed.tzinfo is None and ref.tzinfo is not None:
        ref = ref.replace(tzinfo=None)
    elif parsed.tzinfo is not None and ref.tzinfo is None:
        ref = ref.replace(tzinfo=parsed.tzinfo)
    return max(0, int((ref - parsed).total_seconds()))


def load_review_state(path: Path) -> ReviewState:
    """Load ReviewState from disk, returning empty defaults if missing or invalid."""
    if not path.exists():
        return ReviewState()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ReviewState()
    if not isinstance(raw, dict):
        return ReviewState()

    def _opt_str(key: str) -> str | None:
        val = raw.get(key)
        return val if isinstance(val, str) and val else None

    return ReviewState(
        last_reviewed_id=_opt_str("last_reviewed_id"),
        last_reviewed_timestamp=_opt_str("last_reviewed_timestamp"),
        last_reviewed_at=_opt_str("last_reviewed_at"),
    )


def save_review_state(state: ReviewState, path: Path) -> None:
    """Atomically persist ReviewState to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(state), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def get_unreviewed_entries(entries: list[AuditEntry], state: ReviewState) -> list[AuditEntry]:
    """Return all audit entries newer than the persisted review watermark."""
    if state.last_reviewed_id:
        for idx in range(len(entries) - 1, -1, -1):
            if entries[idx].id == state.last_reviewed_id:
                return entries[idx + 1 :]

    if state.last_reviewed_timestamp:
        cutoff_dt = _parse_iso(state.last_reviewed_timestamp)
        result: list[AuditEntry] = []
        for entry in entries:
            entry_dt = _parse_iso(entry.timestamp)
            if cutoff_dt is not None and entry_dt is not None:
                if entry_dt > cutoff_dt:
                    result.append(entry)
            elif entry.timestamp > state.last_reviewed_timestamp:
                result.append(entry)
        return result

    return list(entries)


def mark_entries_reviewed(
    entries: list[AuditEntry],
    path: Path,
    now: datetime | None = None,
) -> ReviewState:
    """Advance and persist the review watermark to the last entry in `entries`."""
    if not entries:
        return load_review_state(path)
    ref = now or datetime.now().astimezone()
    last = entries[-1]
    state = ReviewState(
        last_reviewed_id=last.id,
        last_reviewed_timestamp=last.timestamp,
        last_reviewed_at=ref.isoformat(timespec="seconds"),
    )
    save_review_state(state, path)
    return state


def summarize_unreviewed(
    unreviewed: list[AuditEntry],
    payload_bytes: int,
    state: ReviewState,
    now: datetime | None = None,
) -> ReviewSummary:
    """Compute count, size, and age summary for unreviewed entries."""
    ref = now or datetime.now().astimezone()
    oldest_ts = unreviewed[0].timestamp if unreviewed else None
    age_seconds = _seconds_between(oldest_ts, ref) if oldest_ts else None
    return ReviewSummary(
        count=len(unreviewed),
        total_bytes=max(0, payload_bytes) if unreviewed else 0,
        oldest_timestamp=oldest_ts,
        age_seconds=age_seconds,
        last_reviewed_at=state.last_reviewed_at,
    )


def format_duration_de(seconds: int | None) -> str:
    """Format an elapsed duration in seconds into concise German text."""
    if seconds is None:
        return "unbekannt"
    if seconds < 60:
        return "< 1 Min."
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} Min."
    hours = minutes // 60
    rem_min = minutes % 60
    if hours < 24:
        return f"{hours} Std. {rem_min} Min." if rem_min else f"{hours} Std."
    days = hours // 24
    rem_hours = hours % 24
    day_label = f"{days} Tag" if days == 1 else f"{days} Tagen"
    if days < 7 and rem_hours:
        return f"{day_label} {rem_hours} Std."
    return day_label


def format_size_de(num_bytes: int) -> str:
    """Format a byte count into German-localized B / KB / MB."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB".replace(".", ",")
    return f"{num_bytes / (1024 * 1024):.1f} MB".replace(".", ",")
