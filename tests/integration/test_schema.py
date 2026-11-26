"""Database schema at metadata level plus offline migration SQL (FR-001, NFR-003, NFR-015).

No live PostgreSQL is needed: the test reads `Base.metadata` and the SQL that
`alembic upgrade head --sql` generates. That doubles as a guard against
model/migration drift (risk hotspot T-04).
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    PrimaryKeyConstraint,
    Table,
    UniqueConstraint,
)

from src.data.models import Base

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"

EXPECTED_TABLES = {
    "work_centers",
    "batches",
    "products",
    "webhook_subscriptions",
    "webhook_deliveries",
}

EXPECTED_COLUMNS: dict[str, set[str]] = {
    "work_centers": {"id", "identifier", "name", "created_at", "updated_at"},
    "batches": {
        "id",
        "is_closed",
        "closed_at",
        "task_description",
        "work_center_id",
        "shift",
        "team",
        "batch_number",
        "batch_date",
        "nomenclature",
        "ekn_code",
        "shift_start",
        "shift_end",
        "created_at",
        "updated_at",
    },
    "products": {
        "id",
        "unique_code",
        "batch_id",
        "is_aggregated",
        "aggregated_at",
        "created_at",
    },
    "webhook_subscriptions": {
        "id",
        "url",
        "events",
        "secret_key",
        "is_active",
        "retry_count",
        "timeout",
        "created_at",
        "updated_at",
    },
    "webhook_deliveries": {
        "id",
        "subscription_id",
        "event_type",
        "payload",
        "status",
        "attempts",
        "response_status",
        "response_body",
        "error_message",
        "delivered_at",
        "created_at",
    },
}

# index name -> expected column order
EXPECTED_INDEXES: dict[str, dict[str, tuple[str, ...]]] = {
    "work_centers": {"ix_work_centers_identifier": ("identifier",)},
    "batches": {
        "ix_batches_is_closed": ("is_closed",),
        "ix_batches_batch_number": ("batch_number",),
        "ix_batches_batch_date": ("batch_date",),
        "ix_batches_shift_start_shift_end": ("shift_start", "shift_end"),
        "ix_batches_created_at_id": ("created_at", "id"),
    },
    "products": {
        "ix_products_unique_code": ("unique_code",),
        "ix_products_batch_id_is_aggregated": ("batch_id", "is_aggregated"),
    },
    "webhook_subscriptions": {},
    "webhook_deliveries": {
        "ix_webhook_deliveries_status_attempts": ("status", "attempts"),
        "ix_webhook_deliveries_subscription_id_created_at": (
            "subscription_id",
            "created_at",
        ),
    },
}

EXPECTED_UNIQUE: dict[str, tuple[tuple[str, ...], str]] = {
    "work_centers": (("identifier",), "uq_work_centers_identifier"),
    "batches": (("batch_number", "batch_date"), "uq_batches_batch_number_batch_date"),
    "products": (("unique_code",), "uq_products_unique_code"),
}

CREATE_TABLE_RE = re.compile(r"CREATE TABLE (?P<name>\w+) \((?P<body>.*?)\n\);", re.DOTALL)


def _table(name: str) -> Table:
    return Base.metadata.tables[name]


def _run_alembic(*args: str) -> str:
    result = subprocess.run(  # noqa: S603 - fixed arguments, no shell involved
        [sys.executable, "-m", "alembic", *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert result.returncode == 0, f"alembic {' '.join(args)} failed:\n{result.stderr}"
    return result.stdout


@pytest.fixture(scope="module")
def upgrade_sql() -> str:
    return _run_alembic("upgrade", "head", "--sql")


@pytest.fixture(scope="module")
def downgrade_sql() -> str:
    return _run_alembic("downgrade", "head:base", "--sql")


def _columns_from_sql(sql: str) -> dict[str, set[str]]:
    parsed: dict[str, set[str]] = {}
    for match in CREATE_TABLE_RE.finditer(sql):
        columns: set[str] = set()
        for line in match.group("body").splitlines():
            stripped = line.strip().rstrip(",")
            if not stripped or stripped.startswith("CONSTRAINT"):
                continue
            columns.add(stripped.split()[0])
        parsed[match.group("name")] = columns
    return parsed


def _default_sql(default: object) -> str:
    """SQL text behind a ServerDefault/ColumnDefault."""
    expression = getattr(default, "arg", default)
    return " ".join(str(expression).split()).lower()


def _check_texts(table_name: str) -> list[str]:
    return [
        " ".join(str(constraint.sqltext).split()).lower()
        for constraint in _table(table_name).constraints
        if isinstance(constraint, CheckConstraint)
    ]


# --- metadata level: tables and columns -------------------------------------


def test_all_five_tables_registered() -> None:
    assert set(Base.metadata.tables) == EXPECTED_TABLES


@pytest.mark.parametrize("table_name", sorted(EXPECTED_COLUMNS))
def test_table_has_exact_column_set(table_name: str) -> None:
    assert {column.name for column in _table(table_name).columns} == EXPECTED_COLUMNS[table_name]


@pytest.mark.parametrize("table_name", sorted(EXPECTED_TABLES))
def test_primary_key_is_id(table_name: str) -> None:
    primary_keys = [
        constraint
        for constraint in _table(table_name).constraints
        if isinstance(constraint, PrimaryKeyConstraint)
    ]
    assert len(primary_keys) == 1
    assert [column.name for column in primary_keys[0].columns] == ["id"]
    assert primary_keys[0].name == f"pk_{table_name}"


# --- NFR-015: UTC time, automatic service fields ----------------------------


def test_every_datetime_column_is_timezone_aware() -> None:
    naive: list[str] = []
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if isinstance(column.type, DateTime) and column.type.timezone is not True:
                naive.append(f"{table.name}.{column.name}")
    assert naive == [], f"datetime columns without timezone=True: {naive}"


def test_batch_date_stays_plain_date() -> None:
    # batch_date is a calendar date of the batch, not a point in time.
    batch_date_type = _table("batches").c.batch_date.type
    assert not isinstance(batch_date_type, DateTime)


@pytest.mark.parametrize("table_name", sorted(EXPECTED_TABLES))
def test_created_at_has_server_default_now(table_name: str) -> None:
    column = _table(table_name).c.created_at  # type: ignore[attr-defined]
    assert column.nullable is False
    assert column.type.timezone is True
    assert column.server_default is not None
    assert _default_sql(column.server_default).endswith("now()")


@pytest.mark.parametrize(
    "table_name", ["work_centers", "batches", "webhook_subscriptions"]
)
def test_updated_at_is_maintained_server_and_orm(table_name: str) -> None:
    column = _table(table_name).c.updated_at  # type: ignore[attr-defined]
    assert column.nullable is False
    assert column.type.timezone is True
    assert column.server_default is not None
    assert _default_sql(column.server_default).endswith("now()")
    # onupdate is a Python-side default: without it updated_at never changes on UPDATE.
    assert column.onupdate is not None
    assert _default_sql(column.onupdate).endswith("now()")


# --- NFR-003: uniqueness and CHECK constraints ------------------------------


@pytest.mark.parametrize("table_name", sorted(EXPECTED_UNIQUE))
def test_unique_constraints_exist_in_database(table_name: str) -> None:
    expected_columns, expected_name = EXPECTED_UNIQUE[table_name]
    uniques = [
        constraint
        for constraint in _table(table_name).constraints
        if isinstance(constraint, UniqueConstraint)
    ]
    matching = [
        constraint
        for constraint in uniques
        if tuple(column.name for column in constraint.columns) == expected_columns
    ]
    assert matching, f"no UNIQUE{expected_columns} on {table_name}"
    assert matching[0].name == expected_name


def test_shift_end_check_constraint() -> None:
    checks = _check_texts("batches")
    assert "shift_end > shift_start" in checks
    names = {c.name for c in _table("batches").constraints if isinstance(c, CheckConstraint)}
    assert names == {"ck_batches_shift_end_gt_shift_start"}


@pytest.mark.parametrize(
    ("expected_name", "expected_sql"),
    [
        ("ck_webhook_subscriptions_retry_count_range", "retry_count >= 0 and retry_count <= 10"),
        ("ck_webhook_subscriptions_timeout_range", "timeout >= 1 and timeout <= 30"),
    ],
)
def test_webhook_subscription_check_constraints(
    expected_name: str, expected_sql: str
) -> None:
    table = _table("webhook_subscriptions")
    checks = {
        constraint.name: " ".join(str(constraint.sqltext).split()).lower()
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert set(checks) == {
        "ck_webhook_subscriptions_retry_count_range",
        "ck_webhook_subscriptions_timeout_range",
    }
    assert checks[expected_name] == expected_sql


def test_webhook_delivery_status_check_constraint() -> None:
    table = _table("webhook_deliveries")
    checks = {
        constraint.name: " ".join(str(constraint.sqltext).split()).lower()
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert list(checks) == ["ck_webhook_deliveries_status_allowed"]
    status_sql = checks["ck_webhook_deliveries_status_allowed"]
    for value in ("pending", "success", "failed"):
        assert value in status_sql


# --- indexes ---------------------------------------------------------------


@pytest.mark.parametrize("table_name", sorted(EXPECTED_INDEXES))
def test_indexes_match_requirements(table_name: str) -> None:
    actual = {
        index.name: tuple(column.name for column in index.columns)
        for index in _table(table_name).indexes
    }
    assert actual == EXPECTED_INDEXES[table_name]


# --- foreign keys ----------------------------------------------------------


def test_foreign_keys_and_delete_rules() -> None:
    foreign_keys = {
        constraint.name: constraint
        for table in Base.metadata.sorted_tables
        for constraint in table.constraints
        if isinstance(constraint, ForeignKeyConstraint)
    }
    assert set(foreign_keys) == {
        "fk_batches_work_center_id_work_centers",
        "fk_products_batch_id_batches",
        "fk_webhook_deliveries_subscription_id_webhook_subscriptions",
    }

    batch_fk = foreign_keys["fk_batches_work_center_id_work_centers"]
    assert [element.target_fullname for element in batch_fk.elements] == ["work_centers.id"]
    assert batch_fk.ondelete == "RESTRICT"

    product_fk = foreign_keys["fk_products_batch_id_batches"]
    assert [element.target_fullname for element in product_fk.elements] == ["batches.id"]
    assert product_fk.ondelete == "RESTRICT"

    delivery_fk = foreign_keys["fk_webhook_deliveries_subscription_id_webhook_subscriptions"]
    assert [element.target_fullname for element in delivery_fk.elements] == [
        "webhook_subscriptions.id"
    ]
    # ADR-12: delivery history goes away together with the subscription.
    assert delivery_fk.ondelete == "CASCADE"


# --- create_all is forbidden (NFR-014, 00-context-transfer §7) ---------------


def test_create_all_is_not_used_in_src() -> None:
    offenders = [
        str(path.relative_to(PROJECT_ROOT))
        for path in sorted(SRC_DIR.rglob("*.py"))
        if "create_all" in path.read_text(encoding="utf-8")
    ]
    assert offenders == [], f"create_all found in: {offenders}"


# --- offline migration: SQL is generated and matches the models -------------


def test_offline_upgrade_generates_schema(upgrade_sql: str) -> None:
    created = _columns_from_sql(upgrade_sql)
    assert set(created) == EXPECTED_TABLES | {"alembic_version"}
    for table_name in EXPECTED_TABLES:
        assert created[table_name] == EXPECTED_COLUMNS[table_name]


def test_offline_upgrade_uses_timestamptz_and_now(upgrade_sql: str) -> None:
    assert "TIMESTAMP WITHOUT TIME ZONE" not in upgrade_sql
    assert upgrade_sql.count("TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL") == 8


def test_offline_upgrade_contains_every_metadata_object_name(upgrade_sql: str) -> None:
    expected: set[str] = set()
    for table in Base.metadata.sorted_tables:
        expected.update(constraint.name for constraint in table.constraints if constraint.name)
        expected.update(index.name for index in table.indexes if index.name)

    missing = sorted(name for name in expected if name not in upgrade_sql)
    assert missing == [], f"present in models but missing from migration: {missing}"


def test_offline_downgrade_drops_every_table(downgrade_sql: str) -> None:
    dropped = set(re.findall(r"DROP TABLE (\w+);", downgrade_sql))
    assert dropped == EXPECTED_TABLES | {"alembic_version"}
