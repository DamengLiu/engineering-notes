from alembic import op
import sqlalchemy as sa
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("system_metadata", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("key", sa.String(255), nullable=False, unique=True),
                    sa.Column("value", sa.Text(), nullable=False),
                    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))

def downgrade():
    op.drop_table("system_metadata")
