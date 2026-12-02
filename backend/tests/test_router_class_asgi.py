"""操作日志路由的 ASGI 采集分支。"""

from __future__ import annotations

import json

from fastapi import APIRouter, FastAPI, Form
from fastapi.responses import Response
from fastapi.testclient import TestClient

from app.core.router_class import OperationLogRoute


def _app() -> FastAPI:
    app = FastAPI()
    r = APIRouter(route_class=OperationLogRoute)
    @r.post("/ok")
    async def ok():
        return {"a": 1}
    @r.post("/form")
    async def form(x: str = Form(...)):
        return {"x": x}
    @r.post("/big")
    async def big():
        return {"a": "x" * 5000}
    @r.post("/badjson")
    async def badjson():
        return Response("{bad", media_type="application/json")
    @r.post("/plain")
    async def plain():
        return Response("plain", media_type="text/plain")
    app.include_router(r)
    return app


def test_router_asgi_paths(monkeypatch) -> None:
    import app.core.router_class as m
    c = TestClient(_app())
    assert c.post("/ok", json={"a": 1}).status_code == 200
    assert c.post("/form", data={"x": "y"}).status_code == 200
    assert c.post("/big", json={"a": "x" * 10000}).status_code == 200
    assert c.post("/badjson").status_code == 200
    assert c.post("/plain").status_code == 200
    monkeypatch.setattr(m, "_redact_sensitive", lambda x: (_ for _ in ()).throw(RuntimeError("x")))
    assert c.post("/ok", json={"a": 1}).status_code == 200
    assert c.post("/form", content=b"bad", headers={"content-type": "multipart/form-data; boundary=x"}).status_code in (200, 400, 422)


def test_operation_log_preserves_existing_background_tasks(monkeypatch) -> None:
    """操作日志不得覆盖业务 BackgroundTasks（RAG reindex 等依赖此行为）。"""
    from fastapi.responses import JSONResponse
    from starlette.background import BackgroundTasks

    import app.core.router_class as m

    ran: list[str] = []

    async def business_task() -> None:
        ran.append("business")

    async def fake_write_log(log_data) -> None:  # noqa: ANN001
        ran.append("log")

    monkeypatch.setattr(m, "_write_operation_log_async", fake_write_log)

    app = FastAPI()
    r = APIRouter(route_class=OperationLogRoute)

    @r.post("/with-bg")
    async def with_bg():
        tasks = BackgroundTasks()
        tasks.add_task(business_task)
        return JSONResponse({"ok": True}, background=tasks)

    app.include_router(r)
    c = TestClient(app)
    assert c.post("/with-bg").status_code == 200
    assert "business" in ran
    assert "log" in ran


def test_attach_background_merges_tasks() -> None:
    from starlette.background import BackgroundTask, BackgroundTasks
    from starlette.responses import Response

    from app.core.router_class import _attach_background

    response = Response()
    response.background = BackgroundTask(lambda: None)
    _attach_background(response, lambda: None)
    assert isinstance(response.background, BackgroundTasks)
    assert len(response.background.tasks) == 2
