from __future__ import annotations

import threading
import time
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import TypeVar

from app.config import Settings, get_settings
from app.shared.errors import DependencyUnavailableError
from app.shared.telemetry import (
    record_circuit_breaker_rejected,
    record_circuit_breaker_state,
    record_circuit_breaker_transition,
)

T = TypeVar("T")

CIRCUIT_BREAKER_DEPENDENCIES = frozenset({"kafka", "minio", "resend", "slack"})

DEFAULT_FAILURE_THRESHOLD = 5
DEFAULT_COOLDOWN_SECONDS = 30.0


class BreakerState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(DependencyUnavailableError):
    def __init__(self, dependency: str) -> None:
        self.dependency = dependency
        super().__init__()


class CircuitBreaker:
    def __init__(
        self,
        dependency: str,
        *,
        enabled: bool = True,
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if dependency not in CIRCUIT_BREAKER_DEPENDENCIES:
            raise ValueError(
                f"Unknown circuit-breaker dependency {dependency!r}; "
                f"expected one of {sorted(CIRCUIT_BREAKER_DEPENDENCIES)}"
            )
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be non-negative")

        self._dependency = dependency
        self._enabled = enabled
        self._failure_threshold = failure_threshold
        self._cooldown_seconds = cooldown_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._state = BreakerState.CLOSED
        self._consecutive_failures = 0
        self._opened_at = 0.0

        record_circuit_breaker_state(self._dependency, self._state.value)

    @classmethod
    def from_settings(
        cls,
        dependency: str,
        settings: Settings | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> CircuitBreaker:
        resolved = settings if settings is not None else get_settings()
        return cls(
            dependency,
            enabled=resolved.circuit_breaker_enabled,
            failure_threshold=resolved.circuit_breaker_failure_threshold,
            cooldown_seconds=resolved.circuit_breaker_cooldown_seconds,
            clock=clock,
        )

    @property
    def dependency(self) -> str:
        return self._dependency

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def state(self) -> BreakerState:
        with self._lock:
            return self._state

    def guard(self) -> None:
        with self._lock:
            if not self._enabled:
                return
            if self._state is BreakerState.CLOSED:
                return
            record_circuit_breaker_rejected(self._dependency)
            raise CircuitOpenError(self._dependency)

    async def call(self, operation: Callable[[], Awaitable[T]]) -> T:
        trial = self._acquire()
        try:
            result = await operation()
        except Exception:
            self._record_failure(trial)
            raise
        except BaseException:
            self._release(trial)
            raise
        else:
            self._record_success(trial)
            return result

    def call_sync(self, operation: Callable[[], T]) -> T:
        trial = self._acquire()
        try:
            result = operation()
        except Exception:
            self._record_failure(trial)
            raise
        except BaseException:
            self._release(trial)
            raise
        else:
            self._record_success(trial)
            return result

    def _acquire(self) -> bool:
        with self._lock:
            if not self._enabled:
                return False

            if self._state is BreakerState.CLOSED:
                return False

            if self._state is BreakerState.HALF_OPEN:
                record_circuit_breaker_rejected(self._dependency)
                raise CircuitOpenError(self._dependency)

            if self._clock() - self._opened_at < self._cooldown_seconds:
                record_circuit_breaker_rejected(self._dependency)
                raise CircuitOpenError(self._dependency)

            self._transition(BreakerState.HALF_OPEN)
            return True

    def _record_success(self, trial: bool) -> None:
        with self._lock:
            if not self._enabled:
                return
            if trial:
                if self._state is BreakerState.HALF_OPEN:
                    self._consecutive_failures = 0
                    self._transition(BreakerState.CLOSED)
                return
            if self._state is BreakerState.CLOSED:
                self._consecutive_failures = 0

    def _record_failure(self, trial: bool) -> None:
        with self._lock:
            if not self._enabled:
                return
            if trial:
                if self._state is BreakerState.HALF_OPEN:
                    self._open()
                return
            if self._state is not BreakerState.CLOSED:
                return
            self._consecutive_failures += 1
            if self._consecutive_failures >= self._failure_threshold:
                self._open()

    def _release(self, trial: bool) -> None:
        if not trial:
            return
        with self._lock:
            if self._state is BreakerState.HALF_OPEN:
                self._open()

    def _open(self) -> None:
        self._opened_at = self._clock()
        self._transition(BreakerState.OPEN)

    def _transition(self, state: BreakerState) -> None:
        if state is self._state:
            return
        self._state = state
        record_circuit_breaker_transition(self._dependency, state.value)
        record_circuit_breaker_state(self._dependency, state.value)


__all__ = [
    "BreakerState",
    "CIRCUIT_BREAKER_DEPENDENCIES",
    "CircuitBreaker",
    "CircuitOpenError",
]
