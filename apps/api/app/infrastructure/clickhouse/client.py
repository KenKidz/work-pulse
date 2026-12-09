from clickhouse_connect import get_client
from clickhouse_connect.driver.client import Client

from app.config import get_settings

_client: Client | None = None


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
    )


def get_clickhouse_client() -> Client:
    global _client
    if _client is None:
        _client = create_clickhouse_client()
    return _client


def dispose_clickhouse() -> None:
    global _client
    if _client is not None:
        _client.close()
    _client = None
