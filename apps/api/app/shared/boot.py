from __future__ import annotations

import os
import sys
from collections.abc import Mapping

REQUIRED_BOOT_KEYS: tuple[str, ...] = (
    "DATABASE_URL",
    "REDIS_URL",
    "KAFKA_BOOTSTRAP_SERVERS",
    "CLICKHOUSE_URL",
    "STORAGE_ENDPOINT",
    "STORAGE_ACCESS_KEY",
    "STORAGE_SECRET_KEY",
    "STORAGE_BUCKET",
)

STRICT_CONFIG_FLAG = "WORKPULSE_STRICT_CONFIG"


def validate_boot_configuration(environ: Mapping[str, str] | None = None) -> None:
    env = os.environ if environ is None else environ
    if env.get(STRICT_CONFIG_FLAG) != "1":
        return

    for key in REQUIRED_BOOT_KEYS:
        if not env.get(key, "").strip():
            print(f"missing configuration: {key}", file=sys.stderr)
            sys.exit(1)
