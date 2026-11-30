---
name: portfolio-management
description: Manage confirmed portfolio state through an auditable transaction ledger.
---

Use `MemoryStore.append_transaction` with explicit confirmation. Derive state
from `MemoryStore.ledger`; do not edit holdings snapshots directly. Reject
duplicate transactions and keep synthetic and actual stores separate.

