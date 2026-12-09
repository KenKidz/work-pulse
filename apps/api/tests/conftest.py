import os

_DEFAULT_TEST_DATABASE_URL = (
    "postgresql+asyncpg://workpulse:workpulse@localhost:5433/workpulse_test"
)
TEST_DATABASE_URL = os.environ.get("DATABASE_TEST_URL", _DEFAULT_TEST_DATABASE_URL)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

_DEFAULT_TEST_REDIS_URL = "redis://localhost:6380/0"
TEST_REDIS_URL = os.environ.get("REDIS_TEST_URL", _DEFAULT_TEST_REDIS_URL)
os.environ["REDIS_URL"] = TEST_REDIS_URL

_DEFAULT_TEST_KAFKA_BOOTSTRAP_SERVERS = "localhost:9093"
TEST_KAFKA_BOOTSTRAP_SERVERS = os.environ.get(
    "KAFKA_TEST_BOOTSTRAP_SERVERS", _DEFAULT_TEST_KAFKA_BOOTSTRAP_SERVERS
)
os.environ["KAFKA_BOOTSTRAP_SERVERS"] = TEST_KAFKA_BOOTSTRAP_SERVERS

_DEFAULT_TEST_CLICKHOUSE_URL = (
    "http://workpulse:workpulse@127.0.0.1:8124/workpulse_test"
)
TEST_CLICKHOUSE_URL = os.environ.get(
    "CLICKHOUSE_TEST_URL", _DEFAULT_TEST_CLICKHOUSE_URL
)
os.environ["CLICKHOUSE_URL"] = TEST_CLICKHOUSE_URL

os.environ["CDC_PROJECTION_DATABASE"] = os.environ.get(
    "CDC_TEST_PROJECTION_DATABASE", ""
)

_DEFAULT_TEST_STORAGE_ENDPOINT = "http://127.0.0.1:9002"
os.environ["STORAGE_ENDPOINT"] = os.environ.get(
    "STORAGE_TEST_ENDPOINT", _DEFAULT_TEST_STORAGE_ENDPOINT
)
os.environ["STORAGE_ACCESS_KEY"] = os.environ.get(
    "STORAGE_TEST_ACCESS_KEY", "workpulse"
)
os.environ["STORAGE_SECRET_KEY"] = os.environ.get(
    "STORAGE_TEST_SECRET_KEY", "workpulse"
)
os.environ["STORAGE_BUCKET"] = os.environ.get("STORAGE_TEST_BUCKET", "documents-test")

for _worker in ("relay", "realtime", "notifications", "payroll", "cdc_sink"):
    os.environ[f"{_worker.upper()}_METRICS_PORT"] = "0"

os.environ["RATE_LIMIT_ENABLED"] = "false"
