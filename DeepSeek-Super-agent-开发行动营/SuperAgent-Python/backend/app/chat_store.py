"""Chat 的同步数据库操作。路由通过线程池调用，每个函数只占用一次短事务。"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.db.chat import messages as m
from app.db.chat import runs as r
from app.db.chat import sessions as s
from app.db.chat import usage as u
from app.db.database import engine
from app.runtime.protocol import Config

cfg = Config()
failures = set()


def now():
    return datetime.now(UTC).isoformat(timespec="microseconds")


def identity():
    return s.c.owner == cfg.chat_owner


def create() -> dict:
    """只保存服务器生成的目录名，首轮运行时再创建目录。"""
    stamp = now()
    item = dict(session_id=uuid4().hex, title="新聊天", created_at=stamp, updated_at=stamp)
    with engine.begin() as db:
        db.execute(
            s.insert().values(
                **item,
                owner=cfg.chat_owner,
                agent="superagent",
                workspace=uuid4().hex,
                cli=cfg.runtime_agent,
                environment=cfg.runtime_env,
            )
        )
    return dict(**item, status="idle")


def owned(db, sid, lock=False):
    # 把归属检查放进查询。准备发送消息时再加行锁，让同一会话的并发请求依次检查占用状态。
    query = select(s).where(identity(), s.c.session_id == sid)
    row = db.execute(query.with_for_update() if lock else query).first()
    if not row or row.session_id != sid:
        raise HTTPException(404)
    return row


def summary(row):
    error = row.blocked
    if (row.cli, row.environment) != (cfg.runtime_agent, cfg.runtime_env) and not error:
        error = "configuration_changed"
    status = "blocked" if error else "running" if row.current_run else "idle"
    if row.session_id in failures:
        status = error = "save_failed"
    return dict(
        session_id=row.session_id,
        title=row.title,
        updated_at=row.updated_at,
        status=status,
        error=error,
    )


def listing() -> dict:
    with engine.connect() as db:
        return dict(
            sessions=[
                summary(row)
                for row in db.execute(
                    select(s)
                    .where(identity())
                    .order_by(s.c.created_at.desc(), s.c.session_id.desc())
                )
            ]
        )


def history(sid: str) -> dict:
    with engine.begin() as db:
        item = summary(owned(db, sid))
        query = (
            select(m, u.c.details)
            .outerjoin(u, m.c.run_id == u.c.run_id)
            .where(m.c.session_id == sid)
            .order_by(m.c.created_at, m.c.message_id)
        )
        item["messages"] = []
        for row in db.execute(query).mappings():
            msg = dict(row)
            details = msg.pop("details")
            msg["usage"] = details if msg["role"] == "assistant" else None
            item["messages"].append(msg)
        return item


def reserve(job):
    """先锁住所属会话。两条消息和占用标记随 Run 一起提交或一起回滚。"""
    sid, rid = job.sid, job.rid
    with engine.begin() as db:
        row = owned(db, sid, True)
        if summary(row)["status"] != "idle":
            raise HTTPException(409)
        job.ref = row.cli_session
        job.path = cfg.runtime_root / row.workspace
        stamp = datetime.now(UTC)
        db.execute(
            r.insert().values(
                run_id=rid,
                session_id=sid,
                **job.ids,
                status="pending",
                config=dict(
                    agent=row.agent,
                    cli=row.cli,
                    environment=row.environment,
                    model=cfg.chat_model,
                    workspace=row.workspace,
                ),
            )
        )
        # 先写入用户消息，再为助手回复留一个空位。结束时更新同一条记录，刷新页面也能看到进行中的一轮。
        for i, role in enumerate(("user", "assistant")):
            db.execute(
                m.insert().values(
                    message_id=job.ids[role + "_message_id"],
                    role=role,
                    session_id=sid,
                    run_id=rid,
                    content="" if i else job.content,
                    status="pending" if i else None,
                    truncated=False,
                    created_at=(stamp + timedelta(microseconds=i)).isoformat(),
                )
            )
        db.execute(
            s.update()
            .where(s.c.session_id == sid)
            .values(
                current_run=rid,
                title=job.content[:40] if row.title == "新聊天" else row.title,
                updated_at=now(),
            )
        )


def progress(job, **values):
    with engine.begin() as db:
        # 旧任务的进度可能晚到，写入前要确认会话仍由它占用。
        if owned(db, job.sid, True).current_run == job.rid:
            db.execute(r.update().where(r.c.run_id == job.rid).values(**values))
            if "status" in values:
                db.execute(
                    m.update()
                    .where(m.c.message_id == job.ids["assistant_message_id"])
                    .values(status=values["status"])
                )


def finish(job, result):
    """旧任务不能释放新任务的占用。重复写入时检查上一次提交是否已经成功。"""
    with engine.begin() as db:
        row = owned(db, job.sid, True)
        if row.current_run != job.rid:
            return
        error = result.get("error")
        ref = result.get("session") or row.cli_session
        block = None
        if result.get("possibly_running") or error == "cleanup_unconfirmed":
            block = "cleanup_unconfirmed"
        elif job.ref and result["status"] == "failed":
            block = "resume_failed"
        elif result.get("started") and (
            not ref
            or row.environment != "local"
            or row.cli == "codex"
            or (row.cli == "mock" and not row.cli_session and result["status"] != "succeeded")
        ):
            block = "resume_unavailable"
        state = dict(status=result["status"], error=error)
        db.execute(
            r.update()
            .where(r.c.run_id == job.rid)
            .values(
                **state,
                runtime_id=result.get("run_id"),
                started_at=result.get("started"),
                ended_at=now(),
            )
        )
        db.execute(
            m.update()
            .where(m.c.message_id == job.ids["assistant_message_id"])
            .values(**state, content=job.text, truncated=job.cut)
        )
        db.execute(
            u.insert().values(run_id=job.rid, cli=row.cli, model=cfg.chat_model, details=job.usage)
        )
        db.execute(
            s.update()
            .where(s.c.session_id == job.sid, s.c.current_run == job.rid)
            .values(current_run=None, cli_session=ref, blocked=block, updated_at=now())
        )


def recover() -> None:
    """单实例首次访问时核对上次中断的占用，不重新提交 CLI。"""
    with engine.begin() as db:
        for row in db.execute(
            select(s).where(identity(), s.c.current_run.is_not(None)).with_for_update()
        ).all():
            state = dict(status="failed", error="service_interrupted")
            db.execute(
                r.update().where(r.c.run_id == row.current_run).values(**state, ended_at=now())
            )
            db.execute(
                m.update()
                .where(m.c.run_id == row.current_run, m.c.role == "assistant")
                .values(**state)
            )
            db.execute(
                s.update()
                .where(s.c.session_id == row.session_id)
                .values(blocked="service_interrupted", current_run=None, updated_at=now())
            )
