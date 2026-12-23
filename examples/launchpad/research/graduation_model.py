"""Synthetic accounting example. No chain, transaction, signing or Raydium API."""
from dataclasses import dataclass
from enum import Enum

class Status(Enum):
    PENDING = "pending"
    COMPLETE = "complete"

@dataclass(frozen=True)
class Snapshot:
    status: Status
    inventory: int
    cash: int
    reserved_fees: int
    mock_inventory: int = 0
    mock_cash: int = 0

def report(s: Snapshot) -> dict:
    fields = (s.inventory, s.cash, s.reserved_fees, s.mock_inventory, s.mock_cash)
    if any(type(n) is not int or n < 0 for n in fields):
        raise ValueError("invalid synthetic balance")
    if s.reserved_fees > s.cash:
        raise ValueError("fees exceed cash")
    return {
        "status": s.status.value,
        "total_inventory": s.inventory + s.mock_inventory,
        "total_cash": s.cash + s.mock_cash,
        "reserved_fees": s.reserved_fees,
    }

def mock_transition(before: Snapshot, outcome: Snapshot) -> str:
    """Check a pair of hypothetical snapshots; never create or execute a pool."""
    try:
        a, b = report(before), report(outcome)
    except ValueError:
        return "invalid"
    if before.status != Status.PENDING or outcome.status != Status.COMPLETE:
        return "review"
    if any(a[k] != b[k] for k in ("total_inventory", "total_cash", "reserved_fees")):
        return "review"
    return "consistent"
