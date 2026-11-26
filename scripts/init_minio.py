"""Create the MinIO buckets declared in the application settings.

The script is idempotent: an existing bucket is reported and left untouched, so
repeated `docker compose up` runs do not fail. The process exits with code 1 when
the buckets cannot be created after all retries.
"""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Iterable

from minio import Minio

from src.core.config import get_settings

ATTEMPTS = 5
RETRY_DELAY_SECONDS = 2

logger = logging.getLogger("init_minio")


def ensure_buckets(client: Minio, buckets: Iterable[str]) -> list[str]:
    """Create the missing buckets and return the names that were created."""
    created: list[str] = []
    for bucket in buckets:
        if client.bucket_exists(bucket):
            logger.info("bucket %s already exists", bucket)
            continue
        client.make_bucket(bucket)
        created.append(bucket)
        logger.info("bucket %s created", bucket)
    return created


def initialise_with_retry(client: Minio, buckets: tuple[str, ...]) -> list[str]:
    """Run `ensure_buckets` until it succeeds; a healthy MinIO still needs warm-up."""
    last_error: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return ensure_buckets(client, buckets)
        except Exception as exc:
            last_error = exc
            logger.warning("attempt %d/%d failed: %s", attempt, ATTEMPTS, exc)
            if attempt < ATTEMPTS:
                time.sleep(RETRY_DELAY_SECONDS)
    raise RuntimeError(f"bucket initialisation failed after {ATTEMPTS} attempts") from last_error


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    settings = get_settings()
    buckets = (
        settings.MINIO_BUCKET_REPORTS,
        settings.MINIO_BUCKET_EXPORTS,
        settings.MINIO_BUCKET_IMPORTS,
    )
    client = Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE,
    )

    try:
        created = initialise_with_retry(client, buckets)
    except RuntimeError:
        logger.error("bucket initialisation aborted")
        return 1

    logger.info("bucket initialisation finished, created: %s", ", ".join(created) or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
