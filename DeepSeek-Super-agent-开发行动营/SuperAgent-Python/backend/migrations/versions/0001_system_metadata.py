from alembic import op
import sqlalchemy as sa
# revision 标识本次迁移，down_revision 指向上一个版本。第一条迁移没有前驱。
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("system_metadata", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("key", sa.String(255), nullable=False, unique=True),
                    sa.Column("value", sa.Text(), nullable=False),
                    sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False))

# 回退这一版会删除整张表及其数据，日常重启服务无需执行降级。
def downgrade():
    op.drop_table("system_metadata")
