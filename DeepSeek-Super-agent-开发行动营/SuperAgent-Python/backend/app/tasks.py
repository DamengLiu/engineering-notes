"""第八讲 HTTP 入口。普通 def 在 FastAPI 线程池执行，异步入口只负责通知调度器。"""

import asyncio
from typing import Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app import chat_store as store
from app import task_files
from app import task_store as db
from app.chat import ok
from app.chat_store import now
from app.db.tasks import artifacts as a
from app.db.tasks import events as e
from app.db.tasks import runs as r
from app.db.tasks import tasks as t
from app.db.tasks import usage
from app.scheduler import clean

router = APIRouter(prefix="/api/v1")


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field("", max_length=200)
    goal: str
    acceptance_criteria: str = ""
    source_session_id: str | None = None
    input_template_id: str | None = None
    parent_task_id: str | None = None


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted", "changes_requested"]
    comment: str = ""


def reviewable(run):
    if not run or not run.cleanup_confirmed or not run.finished_at:
        raise HTTPException(409)


def enqueue(body):
    """创建只保存用户确认的输入，来源会话不自动展开为上下文。"""
    if (
        not body.goal.strip()
        or max(len(s.encode()) for s in (body.goal, body.acceptance_criteria)) > 32768
    ):
        raise HTTPException(422)
    if body.input_template_id is not None and body.input_template_id not in task_files.templates:
        raise HTTPException(404)
    values = body.model_dump()
    values["title"] = body.title.strip() or body.goal.strip().splitlines()[0][:80]
    item = dict(task_id=uuid4().hex, status="queued", created_at=now())
    with store.engine.begin() as conn:
        if body.parent_task_id is not None:
            reviewable(db.lookup(conn, body.parent_task_id)[1])
        if body.source_session_id is not None and not conn.scalar(
            select(store.s.c.session_id).where(
                store.identity(), store.s.c.session_id == body.source_session_id
            )
        ):
            raise HTTPException(404)
        conn.execute(
            t.insert().values(
                **values,
                **item,
                updated_at=item["created_at"],
                owner=store.cfg.chat_owner,
                review_status="pending",
            )
        )
    return item


@router.post("/tasks")
async def create(request: Request, body: Create):
    item = await asyncio.to_thread(enqueue, body)
    request.app.state.scheduler.wake.set()
    return ok(request, item)


@router.get("/input-templates")
def templates(request: Request):
    return ok(
        request,
        dict(
            templates=[
                dict(id=k, name=v[0], description=v[1]) for k, v in task_files.templates.items()
            ]
        ),
    )


@router.get("/tasks")
def listing(request: Request):
    with store.engine.connect() as conn:
        rows = conn.execute(
            select(
                t.c.task_id,
                t.c.title,
                t.c.status,
                t.c.created_at,
                t.c.updated_at,
                t.c.review_status,
                r.c.cleanup_confirmed,
                r.c.status.label("phase"),
            )
            .outerjoin(r)
            .where(db.owned())
            .order_by(t.c.created_at.desc(), t.c.task_id.desc())
        ).mappings()
        return ok(
            request,
            dict(
                tasks=[
                    dict(
                        task_id=row.task_id,
                        title=clean(row.title),
                        status=row.status,
                        created_at=row.created_at,
                        updated_at=row.updated_at,
                        review_status=row.review_status,
                        cleanup_confirmed=bool(row.cleanup_confirmed),
                        stop_requested=row.phase == "stopping",
                    )
                    for row in rows
                ]
            ),
        )


def review_info(task):
    return dict(
        task_id=task.task_id,
        review_status=task.review_status,
        reviewer=task.reviewer,
        reviewed_at=task.reviewed_at,
        review_comment=clean(task.review_comment or ""),
    )


@router.get("/tasks/{tid}")
def detail(request: Request, tid: str):
    with store.engine.connect() as conn:
        task, run = db.lookup(conn, tid)
        data = dict(task)
        del data["owner"]
        for key in ("title", "goal", "acceptance_criteria"):
            data[key] = clean(data[key])
        data.update(
            review_info(task), stop_requested=bool(run and run.status == "stopping"), run=None
        )
        if run:
            summary = {
                k: run[k]
                for k in (
                    "run_id",
                    "status",
                    "cli",
                    "model",
                    "environment",
                    "started_at",
                    "finished_at",
                    "result",
                    "truncated",
                    "error",
                    "cleanup_confirmed",
                    "config",
                )
            }
            summary["usage"] = conn.scalar(
                select(usage.c.metrics).where(usage.c.run_id == run.run_id)
            )
            summary["warnings"] = list(
                conn.scalars(
                    select(e.c.content)
                    .where(e.c.run_id == run.run_id, e.c.type == "warning")
                    .order_by(e.c.sequence)
                )
            )
            data["run"] = summary
        return ok(request, data)


@router.post("/tasks/{tid}/cancel")
async def cancel(request: Request, tid: str):
    return ok(request, await request.app.state.scheduler.cancel(tid))


@router.get("/tasks/{tid}/events")
def events(
    request: Request, tid: str, cursor: str | None = None, limit: int = Query(50, ge=1, le=100)
):
    with store.engine.connect() as conn:
        _, run = db.lookup(conn, tid)
        after = 0
        if cursor is not None:
            prefix, _, number = cursor.partition(".")
            if (
                not run
                or prefix != run.run_id
                or not number.isascii()
                or not number.isdecimal()
                or len(number) > 12
                or not 1 <= int(number) <= run.sequence
            ):
                raise HTTPException(422)
            after = int(number)
        rows = (
            []
            if not run
            else conn.execute(
                select(e.c.sequence, e.c.type, e.c.content, e.c.created_at, e.c.truncated)
                .where(e.c.run_id == run.run_id, e.c.sequence > after)
                .order_by(e.c.sequence)
                .limit(limit + 1)
            )
            .mappings()
            .all()
        )
        items = [dict(row) for row in rows[:limit]]
        last = f"{run.run_id}.{items[-1]['sequence']}" if items else cursor
        return ok(
            request,
            dict(events=items, next_cursor=last if len(rows) > limit else None, resume_cursor=last),
        )


@router.post("/tasks/{tid}/review")
def review(request: Request, tid: str, body: Review):
    if len(body.comment.encode()) > 8192:
        raise HTTPException(422)
    with store.engine.begin() as conn:
        task, run = db.lookup(conn, tid, True)
        reviewable(run)
        if task.review_status != body.status:
            stamp = now()
            conn.execute(
                t.update()
                .where(t.c.task_id == tid)
                .values(
                    review_status=body.status,
                    reviewer=store.cfg.chat_owner,
                    reviewed_at=stamp,
                    review_comment=body.comment,
                    updated_at=stamp,
                )
            )
            task, _ = db.lookup(conn, tid)
        return ok(request, review_info(task))


@router.get("/tasks/{tid}/artifacts")
def files(request: Request, tid: str):
    with store.engine.connect() as conn:
        task, run = db.lookup(conn, tid)
        items = []
        if run:
            for row in conn.execute(select(a).where(a.c.run_id == run.run_id)).mappings():
                item = dict(row)
                del item["path"]
                item["download_url"] = (
                    f"/api/v1/tasks/{task.task_id}/artifacts/{row.artifact_id}/content"
                )
                items.append(item)
        return ok(request, dict(artifacts=items))


@router.get("/tasks/{tid}/artifacts/{aid}/content")
def download(tid: str, aid: str):
    """按归属重新解析，始终作为附件响应，防止 HTML 在本站执行。"""
    with store.engine.connect() as conn:
        _, run = db.lookup(conn, tid)
        if not run:
            raise HTTPException(404)
        row = conn.execute(
            select(a).where(a.c.run_id == run.run_id, a.c.artifact_id == aid)
        ).first()
        if not row or row.path != "results/" + row.name:
            raise HTTPException(404)
    try:
        path, size = task_files.inspect_file(run.workspace, row.name)
        with path.open("rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size or size != row.size:
            raise HTTPException(404)
    except (OSError, ValueError):
        raise HTTPException(404) from None
    return Response(
        data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row.name),
            "X-Content-Type-Options": "nosniff",
        },
    )
