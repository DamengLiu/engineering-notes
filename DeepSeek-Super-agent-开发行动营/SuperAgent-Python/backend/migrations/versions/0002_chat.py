"""Chat 的四张表。CLI 关联随会话保存，费用与用量按轮保存。"""

from sqlalchemy import JSON, Boolean, Column, ForeignKey, String, Table, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from alembic import op
from sqlalchemy import MetaData

# 保留第 07 讲建表时的结构快照。以后应用模型变化，重放 0002 时仍应创建相同的四张表。
metadata = MetaData()
revision = "0002"
down_revision = "0001"


def key(name):
    return Column(name, String(32), primary_key=True)


def field(name, size=64, optional=False):
    return Column(name, String(size), nullable=optional)


def session_ref():
    return Column("session_id", ForeignKey("chat_sessions.session_id"), nullable=False, index=True)


sessions = Table(
    "chat_sessions",
    metadata,
    key("session_id"),
    field("owner"),
    field("agent"),
    field("workspace"),
    field("title", 128),
    field("current_run", 32, True),
    field("blocked", 64, True),
    field("cli"),
    field("environment"),
    Column("cli_session", Text),
    field("created_at"),
    field("updated_at"),
)
runs = Table(
    "chat_runs",
    metadata,
    key("run_id"),
    session_ref(),
    field("user_message_id", 32),
    field("assistant_message_id", 32),
    Column("config", JSON, nullable=False),
    field("runtime_id", 128, True),
    field("status"),
    field("started_at", 64, True),
    field("ended_at", 64, True),
    field("error", 64, True),
)
messages = Table(
    "chat_messages",
    metadata,
    key("message_id"),
    session_ref(),
    Column("run_id", ForeignKey("chat_runs.run_id"), nullable=False, index=True),
    field("role"),
    Column("content", Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False),
    field("status", 64, True),
    Column("truncated", Boolean, nullable=False),
    field("error", 64, True),
    field("created_at"),
)
usage = Table(
    "chat_usage",
    metadata,
    Column("run_id", ForeignKey("chat_runs.run_id"), primary_key=True),
    field("cli"),
    field("model", 255, True),
    Column("details", JSON, nullable=False),
)


def upgrade():
    metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    metadata.drop_all(op.get_bind(), checkfirst=False)
