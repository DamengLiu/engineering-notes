"""调度器在线程池调用这些短事务。领取成功后才能把任务交给 Worker。"""

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app import chat_store as store
from app.chat_store import now
from app.db.tasks import artifacts, usage
from app.db.tasks import events as e
from app.db.tasks import runs as r
from app.db.tasks import tasks as t


def owned():
    return t.c.owner == store.cfg.chat_owner


def lookup(db, tid, lock=False):
    """先核验归属，避免通过运行、文件等子资源绕过身份检查。"""
    q = select(t).where(owned(), t.c.task_id == tid)
    task = db.execute(q.with_for_update() if lock else q).mappings().first()
    if not task:
        raise HTTPException(404)
    run = db.execute(select(r).where(r.c.task_id == tid)).mappings().first()
    return task, run


def claim():
    """条件更新和唯一 Run 同时提交。队列中的任务不会提前占用工作区。"""
    cfg = store.cfg
    with store.engine.begin() as db:
        task = (
            db.execute(
                select(t)
                .where(owned(), t.c.status == "queued")
                .order_by(t.c.created_at, t.c.task_id)
                .limit(1)
            )
            .mappings()
            .first()
        )
        if not task:
            return None
        stamp = now()
        if not db.execute(
            t.update()
            .where(t.c.task_id == task.task_id, t.c.status == "queued")
            .values(status="running", updated_at=stamp)
        ).rowcount:
            return None
        rid = uuid4().hex
        workspace = uuid4().hex
        db.execute(
            r.insert().values(
                task_id=task.task_id,
                run_id=rid,
                workspace=workspace,
                status="running",
                cli=cfg.runtime_agent,
                environment=cfg.runtime_env,
                model=cfg.chat_model,
                config=dict(timeout=cfg.runtime_timeout, tools="runtime_default"),
                started_at=stamp,
                sequence=0,
                truncated=False,
                cleanup_confirmed=False,
            )
        )
        return dict(task, run_id=rid, workspace=workspace)


def record(db, rid, kind=None, content="", cut=False, **changes):
    """先锁住 Run 分配序号。提醒和普通输出经过同一入口，终态之后不再写入。"""
    row = db.execute(select(r).where(r.c.run_id == rid).with_for_update()).first()
    if row.status not in ("running", "stopping"):
        return False
    if kind:
        changes["sequence"] = row.sequence + 1
        db.execute(
            e.insert().values(
                run_id=rid,
                sequence=row.sequence + 1,
                type=kind,
                content=content,
                truncated=cut,
                created_at=now(),
            )
        )
    if changes:
        db.execute(r.update().where(r.c.run_id == rid).values(**changes))
    return True


def save(*args, **kwargs):
    with store.engine.begin() as db:
        return record(db, *args, **kwargs)


def complete(db, tid, rid, status, error, **values):
    stamp = now()
    if error:
        record(db, rid, "error", error)
    if not record(
        db, rid, "finished", status, status=status, error=error, finished_at=stamp, **values
    ):
        return False
    db.execute(
        t.update()
        .where(t.c.task_id == tid, t.c.status == "running")
        .values(status=status, updated_at=stamp)
    )
    return True


def finish(task, status, error, metrics, files, **values):
    """用量、文件和 finished 在同一个事务落库。重试不会追加第二份。"""
    rid = task["run_id"]
    with store.engine.begin() as db:
        if not complete(db, task["task_id"], rid, status, error, **values):
            return
        db.execute(
            usage.insert().values(
                run_id=rid, cli=store.cfg.runtime_agent, model=store.cfg.chat_model, metrics=metrics
            )
        )
        for item in files:
            db.execute(artifacts.insert().values(run_id=rid, **item))


def recover():
    """只处理本开发身份的旧运行。数据库中断记录并不能证明旧进程已退出。"""
    with store.engine.begin() as db:
        rows = db.execute(
            select(t.c.task_id, r.c.run_id)
            .outerjoin(r)
            .where(owned(), (t.c.status == "running") | r.c.status.in_(["running", "stopping"]))
        ).all()
        for tid, rid in rows:
            if rid:
                complete(
                    db, tid, rid, "interrupted", "service_interrupted", cleanup_confirmed=False
                )
            db.execute(
                t.update()
                .where(t.c.task_id == tid, t.c.status == "running")
                .values(status="interrupted", updated_at=now())
            )


def running_ids():
    """巡检只读当前身份仍在运行的记录，不触碰 Runtime 事件流。"""
    with store.engine.connect() as conn:
        return set(
            conn.scalars(
                select(r.c.run_id)
                .join(t)
                .where(owned(), t.c.status == "running", r.c.status.in_(["running", "stopping"]))
            )
        )


def cancel_queued(tid):
    with store.engine.begin() as db:
        changed = db.execute(
            t.update()
            .where(owned(), t.c.task_id == tid, t.c.status == "queued")
            .values(status="cancelled", updated_at=now())
        ).rowcount
        task, run = lookup(db, tid)
        return bool(changed), task.status, bool(run and run.status == "stopping")
