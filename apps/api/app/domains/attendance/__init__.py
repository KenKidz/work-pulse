"""Attendance domain — check-in/out records, lateness and the workforce board.

Spec: `.ai/features/attendance.md`. Pure business logic: services depend on
repository protocols, the audit port, the transactional outbox port and the
attendance/location lookup ports; Postgres adapters live in
`app.infrastructure.postgres`. Mutations append the `events.py` payloads to the
outbox in the same transaction (ADR 0012); the relay publishes them.
"""
