"""initial smart air schema

Revision ID: 606cd4327a9d
Revises: 
Create Date: 2026-12-24 16:58:22.729061
"""

revision = '606cd4327a9d'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    from alembic import op
    from backend.database import Base

    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    from alembic import op
    from backend.database import Base

    Base.metadata.drop_all(bind=op.get_bind())
