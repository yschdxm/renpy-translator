"""合成实测 SQLite 预算控制的真实行为回归测试。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.trial_budget import TrialBudget


def test_reserve_settle_summary_lifecycle(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "budget.sqlite"
    budget = TrialBudget(db_path)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 0, "attempts": 0}

    t1 = budget.reserve(120)
    assert isinstance(t1, str) and t1
    assert budget.summary() == {"reserved_fen": 120, "spent_fen": 0, "attempts": 1}

    budget.settle(t1, 45)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 45, "attempts": 1}

    t2 = budget.reserve(55)
    budget.settle(t2, 0)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 45, "attempts": 2}


@pytest.mark.parametrize("bad_max", [0, -1, -500, True, False, 1.5, None, "10"])
def test_reserve_rejects_invalid_upper_bound(tmp_path: Path, bad_max: object) -> None:
    budget = TrialBudget(tmp_path / "budget.sqlite")
    with pytest.raises(ValueError):
        budget.reserve(bad_max)  # type: ignore[arg-type]
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 0, "attempts": 0}


def test_settle_rejects_invalid_ticket_and_amount(tmp_path: Path) -> None:
    budget = TrialBudget(tmp_path / "budget.sqlite")
    ticket = budget.reserve(100)

    for bad_ticket in ["", None, 123, "missing-ticket"]:
        with pytest.raises(ValueError):
            budget.settle(bad_ticket, 10)  # type: ignore[arg-type]

    for bad_actual in [-1, True, False, 2.5, None, "10"]:
        with pytest.raises(ValueError):
            budget.settle(ticket, bad_actual)  # type: ignore[arg-type]

    assert budget.summary() == {"reserved_fen": 100, "spent_fen": 0, "attempts": 1}


def test_cap_enforced_at_500_fen_boundary(tmp_path: Path) -> None:
    budget = TrialBudget(tmp_path / "budget.sqlite")
    t1 = budget.reserve(300)
    t2 = budget.reserve(200)
    assert budget.summary() == {"reserved_fen": 500, "spent_fen": 0, "attempts": 2}

    with pytest.raises(ValueError):
        budget.reserve(1)
    assert budget.summary() == {"reserved_fen": 500, "spent_fen": 0, "attempts": 2}

    # 结算 t1 实际只花了 150 分，释放 150 分余量
    budget.settle(t1, 150)
    assert budget.summary() == {"reserved_fen": 200, "spent_fen": 150, "attempts": 2}

    t3 = budget.reserve(150)
    assert t3 != t2
    with pytest.raises(ValueError):
        budget.reserve(1)
    assert budget.summary() == {"reserved_fen": 350, "spent_fen": 150, "attempts": 3}


def test_stream_disconnect_and_restart_keeps_unsettled_reserved(tmp_path: Path) -> None:
    db_path = tmp_path / "budget.sqlite"
    first = TrialBudget(db_path)
    # 模拟发送前预留成功，但断流导致未调用 settle
    _disconnected_ticket = first.reserve(260)
    del first

    restarted = TrialBudget(db_path)
    assert restarted.summary() == {"reserved_fen": 260, "spent_fen": 0, "attempts": 1}

    restarted.reserve(240)
    assert restarted.summary() == {"reserved_fen": 500, "spent_fen": 0, "attempts": 2}

    with pytest.raises(ValueError):
        restarted.reserve(1)


def test_duplicate_settlement_is_idempotent_or_rejects_mismatch(tmp_path: Path) -> None:
    budget = TrialBudget(tmp_path / "budget.sqlite")
    ticket = budget.reserve(100)
    budget.settle(ticket, 80)

    # 同金额重复结算不重复扣费
    budget.settle(ticket, 80)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 80, "attempts": 1}

    # 不同金额重复结算必须拒绝，且保留原金额
    with pytest.raises(ValueError):
        budget.settle(ticket, 50)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 80, "attempts": 1}


def test_actual_overrun_blocks_future_reserves(tmp_path: Path) -> None:
    budget = TrialBudget(tmp_path / "budget.sqlite")
    ticket = budget.reserve(100)
    budget.settle(ticket, 520)
    assert budget.summary() == {"reserved_fen": 0, "spent_fen": 520, "attempts": 1}

    with pytest.raises(ValueError):
        budget.reserve(1)


def test_concurrent_threads_never_exceed_cap(tmp_path: Path) -> None:
    db_path = tmp_path / "budget.sqlite"
    TrialBudget(db_path)

    def attempt_reserve(_: int) -> str | None:
        try:
            return TrialBudget(db_path).reserve(50)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(attempt_reserve, range(20)))

    tickets = [r for r in results if r is not None]
    assert len(tickets) == 10
    assert len(set(tickets)) == 10
    assert TrialBudget(db_path).summary() == {
        "reserved_fen": 500,
        "spent_fen": 0,
        "attempts": 10,
    }


def test_concurrent_processes_never_exceed_cap(tmp_path: Path) -> None:
    db_path = tmp_path / "budget.sqlite"
    TrialBudget(db_path)
    repo_root = Path(__file__).resolve().parent.parent
    worker_code = (
        "from pathlib import Path\n"
        "from scripts.trial_budget import TrialBudget\n"
        f"b = TrialBudget(Path({str(db_path)!r}))\n"
        "try:\n"
        "    print('OK:' + b.reserve(100))\n"
        "except ValueError:\n"
        "    print('FULL')\n"
    )
    procs = [
        subprocess.Popen(
            [sys.executable, "-c", worker_code],
            cwd=repo_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(10)
    ]
    outputs = []
    for proc in procs:
        out, err = proc.communicate(timeout=30)
        assert proc.returncode == 0, err
        outputs.append(out.strip())

    ok = [line for line in outputs if line.startswith("OK:")]
    full = [line for line in outputs if line == "FULL"]
    assert len(ok) == 5
    assert len(full) == 5
    assert len(set(ok)) == 5
    assert TrialBudget(db_path).summary() == {
        "reserved_fen": 500,
        "spent_fen": 0,
        "attempts": 5,
    }
