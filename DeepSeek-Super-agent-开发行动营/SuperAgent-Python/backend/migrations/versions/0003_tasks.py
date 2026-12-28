"""第八讲表结构。每个任务只允许领取一次，事件序号在一次运行内唯一。"""

from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, Table, Text, Index
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from alembic import op
from sqlalchemy import MetaData, String

revision = "0003"
down_revision = "0002"
metadata = MetaData()
sessions = Table("chat_sessions", metadata, Column("session_id", String(32), primary_key=True))


def key(name):
    return Column(name, String(32), primary_key=True)


def field(name, size=64, optional=False):
    return Column(name, String(size), nullable=optional)


large = Text().with_variant(MEDIUMTEXT(), "mysql")

tasks = Table(
    "tasks",
    metadata,
    key("task_id"),
    field("owner"),
    field("title", 200),
    Column("goal", Text, nullable=False),
    Column("acceptance_criteria", Text, nullable=False),
    Column("source_session_id", ForeignKey("chat_sessions.session_id")),
    Column("parent_task_id", ForeignKey("tasks.task_id")),
    field("input_template_id", 64, True),
    field("status"),
    field("review_status"),
    field("reviewer", 64, True),
    field("reviewed_at", 64, True),
    Column("review_comment", Text),
    field("created_at"),
    field("updated_at"),
    Index("ix_tasks_queue", "owner", "status", "created_at", "task_id"),
)

runs = Table(
    "task_runs",
    metadata,
    key("run_id"),
    Column("task_id", ForeignKey("tasks.task_id"), unique=True, nullable=False),
    field("runtime_id", 64, True),
    Column("cli_session", Text),
    field("cli"),
    field("model", 255, True),
    field("environment"),
    field("workspace"),
    Column("config", JSON),
    field("status"),
    field("started_at"),
    field("finished_at", 64, True),
    Column("result", large),
    field("error", 64, True),
    Column("truncated", Boolean),
    Column("resource", JSON),
    Column("cleanup_confirmed", Boolean),
    Column("sequence", Integer),
)


def ref(primary=False):
    return Column(
        "run_id",
        ForeignKey("task_runs.run_id"),
        primary_key=primary,
        nullable=False,
        index=not primary,
    )


events = Table(
    "task_events",
    metadata,
    ref(True),
    Column("sequence", Integer, primary_key=True),
    field("type"),
    field("created_at"),
    Column("content", large),
    Column("truncated", Boolean),
)
usage = Table(
    "task_usage",
    metadata,
    ref(True),
    field("cli"),
    field("model", 255, True),
    Column("metrics", JSON),
)
artifacts = Table(
    "task_artifacts",
    metadata,
    key("artifact_id"),
    ref(),
    field("name", 255),
    field("type"),
    field("path", 512),
    Column("size", Integer),
    field("created_at"),
)

tables = [tasks, runs, events, usage, artifacts]


def upgrade():
    metadata.create_all(op.get_bind(), tables=tables, checkfirst=False)


def downgrade():
    metadata.drop_all(op.get_bind(), tables=tables, checkfirst=False)
