"""identity hardening: normalized emails and unique employee link

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-04 17:45:00.000000

Enforces trimmed lowercase user emails (`ck_users_email_normalized`, making the
existing `uq_users_email` index case-insensitive) and adds the partial unique
index backstop on `(tenant_id, employee_id) WHERE employee_id IS NOT NULL` so
concurrent account creations/updates cannot link two users to one employee.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE users SET email = lower(btrim(email)) "
        "WHERE email <> lower(btrim(email))"
    )
    op.create_check_constraint(
        "ck_users_email_normalized",
        "users",
        "email = lower(btrim(email))",
    )
    op.create_index(
        "uq_users_tenant_employee",
        "users",
        ["tenant_id", "employee_id"],
        unique=True,
        postgresql_where=sa.text("employee_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_users_tenant_employee", table_name="users")
    op.drop_constraint("ck_users_email_normalized", "users", type_="check")
