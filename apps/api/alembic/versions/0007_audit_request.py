"""Which request an audited change came from."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_audit_request"
down_revision: str | None = "0006_catalog_complaints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("audit_log", sa.Column("request_id", sa.Text(), nullable=True))
    op.add_column("audit_log", sa.Column("ip", postgresql.INET(), nullable=True))


def downgrade() -> None:
    op.drop_column("audit_log", "ip")
    op.drop_column("audit_log", "request_id")
