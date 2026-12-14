import threading
from typing import Any

from clickhouse_connect import get_client
from clickhouse_connect.driver.client import Client
from clickhouse_connect.driver.httputil import get_pool_manager

from app.config import get_settings

_lock = threading.Lock()
_pool_mgr: Any = None
_thread_local = threading.local()
_clients: set[Client] = set()


def _shared_pool_manager() -> Any:
    global _pool_mgr
    with _lock:
        if _pool_mgr is None:
            _pool_mgr = get_pool_manager()
        return _pool_mgr


def create_clickhouse_client(
    *,
    database: str | None = None,
    connect_timeout: int = 2,
    send_receive_timeout: int = 30,
    query_retries: int = 2,
) -> Client:
    return get_client(
        dsn=get_settings().clickhouse_url,
        database=database,
        connect_timeout=connect_timeout,
        send_receive_timeout=send_receive_timeout,
        query_retries=query_retries,
        client_name="workpulse",
        autogenerate_session_id=False,
        pool_mgr=_shared_pool_manager(),
    )


def get_clickhouse_client() -> Client:
    client: Client | None = getattr(_thread_local, "client", None)
    if client is not None:
        with _lock:
            if client in _clients:
                return client
    client = create_clickhouse_client()
    with _lock:
        _clients.add(client)
    _thread_local.client = client
    return client


def dispose_clickhouse() -> None:
    global _pool_mgr
    with _lock:
        clients = list(_clients)
        _clients.clear()
        pool_mgr = _pool_mgr
        _pool_mgr = None
    _thread_local.client = None
    for client in clients:
        client.close()
    if pool_mgr is not None:
        pool_mgr.clear()
