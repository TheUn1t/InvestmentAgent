---
name: memory-management
description: Initialize, validate, retrieve, update, and recover persistent investment memory.
---

Session lifecycle: determine mode and portfolio; load and validate the context
index; rebuild derived indexes if needed; retrieve profile, ledger, active
theses, pending decisions, and stale research; run the appropriate existing
workflow; persist outputs immediately; rebuild context. Keep retrieval scoped
to the task, preserve history, validate references, and never put secrets or
large evidence bodies in `context.json`.

