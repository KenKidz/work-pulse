from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from app.infrastructure.clickhouse import client as ch_client
from app.infrastructure.clickhouse.reports import ClickhouseReportsRepository


class _FakePoolManager:
    def __init__(self) -> None:
        self.cleared = 0

    def clear(self) -> None:
        self.cleared += 1


class _FakeClient:
    def __init__(self, kwargs: dict[str, Any]) -> None:
        self.kwargs = kwargs
        self.closed = 0

    def close(self) -> None:
        self.closed += 1

    def query(self, _sql: str, *, parameters: dict[str, Any]) -> Any:
        del parameters

        class _Result:
            result_rows = [(1,)]

        return _Result()


def test_clickhouse_client_is_thread_local_stateless_and_disposes_all_threads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ch_client.dispose_clickhouse()
    pools: list[_FakePoolManager] = []
    created: list[_FakeClient] = []

    def _fake_pool_manager() -> _FakePoolManager:
        pool = _FakePoolManager()
        pools.append(pool)
        return pool

    def _fake_get_client(**kwargs: Any) -> _FakeClient:
        instance = _FakeClient(kwargs)
        created.append(instance)
        return instance

    monkeypatch.setattr(ch_client, "get_pool_manager", _fake_pool_manager)
    monkeypatch.setattr(ch_client, "get_client", _fake_get_client)

    try:
        main_a = ch_client.get_clickhouse_client()
        main_b = ch_client.get_clickhouse_client()
        assert main_a is main_b

        with ThreadPoolExecutor(max_workers=2) as executor:
            first_worker = executor.submit(ch_client.get_clickhouse_client).result()
            second_worker = executor.submit(
                lambda: (
                    ch_client.get_clickhouse_client(),
                    ch_client.get_clickhouse_client(),
                )
            ).result()

        assert first_worker is not main_a
        assert second_worker[0] is second_worker[1]
        assert len(pools) == 1
        for instance in created:
            assert instance.kwargs["autogenerate_session_id"] is False
            assert instance.kwargs["pool_mgr"] is pools[0]

        ch_client.dispose_clickhouse()
        assert all(instance.closed == 1 for instance in created)
        assert pools[0].cleared == 1

        fresh = ch_client.get_clickhouse_client()
        assert fresh is not main_a
        assert len(pools) == 2
    finally:
        ch_client.dispose_clickhouse()


def test_reports_repository_resolves_client_factory_on_query_thread() -> None:
    resolved_clients: list[_FakeClient] = []

    def _factory() -> Any:
        instance = _FakeClient({})
        resolved_clients.append(instance)
        return instance

    repo = ClickhouseReportsRepository(_factory)
    assert resolved_clients == []

    repo.ensure_ready()
    assert len(resolved_clients) == 1
