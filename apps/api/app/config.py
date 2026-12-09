from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "WorkPulse API"
    version: str = "0.1.0"
    environment: str = "development"

    readyz_timeout_seconds: float = Field(default=2.0, gt=0, allow_inf_nan=False)

    cors_origins: list[str] = ["http://localhost:3000"]

    database_url: str = (
        "postgresql+asyncpg://workpulse:workpulse@localhost:5434/workpulse"
    )
    database_test_url: str = (
        "postgresql+asyncpg://workpulse:workpulse@localhost:5433/workpulse_test"
    )

    redis_url: str = "redis://localhost:6379/0"

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_events_topic: str = "workpulse.events"
    kafka_events_topic_partitions: int = 1
    relay_batch_size: int = 100
    relay_poll_seconds: float = 1.0
    relay_backoff_base_seconds: float = 1.0
    relay_backoff_max_seconds: float = 30.0

    realtime_consumer_group: str = "workpulse-realtime"
    realtime_poll_seconds: float = 1.0
    realtime_backoff_base_seconds: float = 1.0
    realtime_backoff_max_seconds: float = 30.0

    notifications_consumer_group: str = "workpulse-notifications"
    notifications_poll_seconds: float = 1.0
    notifications_backoff_base_seconds: float = 1.0
    notifications_backoff_max_seconds: float = 30.0
    notifications_send_max_attempts: int = 3
    notifications_send_backoff_base_seconds: float = 0.5

    resend_api_key: str | None = None
    resend_from_address: str | None = None
    slack_bot_token: str | None = None
    slack_channel_id: str | None = None

    payroll_worker_batch_size: int = 10
    payroll_worker_poll_seconds: float = 1.0
    payroll_worker_backoff_base_seconds: float = 1.0
    payroll_worker_backoff_max_seconds: float = 30.0

    clickhouse_url: str = "http://workpulse:workpulse@127.0.0.1:8123/workpulse"
    clickhouse_test_url: str = (
        "http://workpulse:workpulse@127.0.0.1:8124/workpulse_test"
    )

    cdc_sink_consumer_group: str = "workpulse-cdc-sink"
    cdc_projection_database: str = ""
    cdc_connect_url: str = "http://localhost:8083"
    cdc_connector_name: str = "workpulse-cdc"
    cdc_slot_name: str = "workpulse_cdc"
    cdc_health_poll_seconds: float = 15.0
    cdc_poll_seconds: float = 1.0
    cdc_backoff_base_seconds: float = 1.0
    cdc_backoff_max_seconds: float = 30.0

    storage_endpoint: str = "http://127.0.0.1:9000"
    storage_access_key: str = "workpulse"
    storage_secret_key: str = "workpulse"
    storage_bucket: str = "documents"
    storage_upload_ttl_seconds: int = 600
    storage_download_ttl_seconds: int = 300
    storage_connect_timeout_seconds: float = Field(default=3.0, gt=0)
    storage_read_timeout_seconds: float = Field(default=5.0, gt=0)

    storage_test_endpoint: str = "http://127.0.0.1:9002"
    storage_test_access_key: str = "workpulse"
    storage_test_secret_key: str = "workpulse"
    storage_test_bucket: str = "documents-test"

    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = "workpulse"
    relay_metrics_port: int = 9101
    realtime_metrics_port: int = 9102
    notifications_metrics_port: int = 9103
    payroll_metrics_port: int = 9104
    cdc_sink_metrics_port: int = 9106

    circuit_breaker_enabled: bool = True
    circuit_breaker_failure_threshold: int = Field(default=5, ge=1)
    circuit_breaker_cooldown_seconds: float = Field(
        default=30.0, ge=0, allow_inf_nan=False
    )

    rate_limit_enabled: bool = True
    rate_limit_trusted_proxies: list[str] = []
    rate_limit_auth_max_requests: int = Field(default=30, ge=1)
    rate_limit_auth_window_seconds: float = Field(
        default=60.0, gt=0, allow_inf_nan=False
    )
    rate_limit_mutation_max_requests: int = Field(default=120, ge=1)
    rate_limit_mutation_window_seconds: float = Field(
        default=60.0, gt=0, allow_inf_nan=False
    )

    session_ttl_days: int = 7
    session_cookie_secure: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
