"""合成实测用 5 元上限跨并发/重启 SQLite 预算控制。"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator
import uuid

DEFAULT_CAP_FEN = 500
_BUSY_TIMEOUT_MS = 30_000


def _validate_fen(value: object, *, name: str, allow_zero: bool) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须是整数（单位：人民币分）")
    minimum = 0 if allow_zero else 1
    if value < minimum:
        op = "大于等于 0" if allow_zero else "大于 0"
        raise ValueError(f"{name} 必须{op}（单位：人民币分）")
    return value


class TrialBudget:
    """以 SQLite 持久化强制限制累计预算不超过 500 分（5 元）的预留/结算器。"""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.cap_fen = DEFAULT_CAP_FEN
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS budget_entries (
                    ticket TEXT PRIMARY KEY,
                    reserved_fen INTEGER NOT NULL CHECK (reserved_fen > 0),
                    actual_fen INTEGER CHECK (actual_fen IS NULL OR actual_fen >= 0),
                    status TEXT NOT NULL CHECK (status IN ('reserved', 'settled'))
                )
                """
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(
            self.path,
            timeout=_BUSY_TIMEOUT_MS / 1000.0,
            isolation_level=None,
        )
        try:
            conn.execute(f"PRAGMA busy_timeout = {_BUSY_TIMEOUT_MS}")
            conn.execute("PRAGMA journal_mode = WAL")
            yield conn
        finally:
            conn.close()

    def reserve(self, max_fen: int) -> str:
        """预留本次调用的计费上界（分）；超限或上界不明时抛出 ValueError。"""
        amount = _validate_fen(max_fen, name="max_fen", allow_zero=False)
        ticket = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                (used_fen,) = conn.execute(
                    """
                    SELECT COALESCE(SUM(
                        CASE WHEN status = 'settled' THEN actual_fen ELSE reserved_fen END
                    ), 0)
                    FROM budget_entries
                    """
                ).fetchone()
                if used_fen + amount > self.cap_fen:
                    raise ValueError(
                        f"预算超限：已占用 {used_fen} 分，本次预留 {amount} 分，"
                        f"上限 {self.cap_fen} 分"
                    )
                conn.execute(
                    """
                    INSERT INTO budget_entries (ticket, reserved_fen, actual_fen, status)
                    VALUES (?, ?, NULL, 'reserved')
                    """,
                    (ticket, amount),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return ticket

    def settle(self, ticket: str, actual_fen: int) -> None:
        """按实际花费结算票据；同金额重复结算幂等，不同金额或未知票据抛出 ValueError。"""
        if not isinstance(ticket, str) or not ticket:
            raise ValueError("ticket 必须是非空字符串")
        actual = _validate_fen(actual_fen, name="actual_fen", allow_zero=True)
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT status, actual_fen FROM budget_entries WHERE ticket = ?",
                    (ticket,),
                ).fetchone()
                if row is None:
                    raise ValueError(f"未知的预算票据: {ticket}")
                status, existing_actual = row
                if status == "settled":
                    if existing_actual != actual:
                        raise ValueError(f"票据已结算且金额不一致: {ticket}")
                    conn.execute("ROLLBACK")
                    return
                conn.execute(
                    """
                    UPDATE budget_entries
                    SET actual_fen = ?, status = 'settled'
                    WHERE ticket = ? AND status = 'reserved'
                    """,
                    (actual, ticket),
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def summary(self) -> dict[str, int]:
        """返回当前未结算预留额、已结算花费和总尝试次数。"""
        with self._connect() as conn:
            reserved_fen, spent_fen, attempts = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN status = 'reserved' THEN reserved_fen ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN status = 'settled' THEN actual_fen ELSE 0 END), 0),
                    COUNT(*)
                FROM budget_entries
                """
            ).fetchone()
        return {
            "reserved_fen": int(reserved_fen),
            "spent_fen": int(spent_fen),
            "attempts": int(attempts),
        }
