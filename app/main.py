from hmac import compare_digest
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import load_settings
from app.db import connect
from app.service import (
    BusinessError,
    approve_refund,
    create_refund_request,
    execute_refund,
    get_order,
    get_refund,
    list_orders,
    reject_refund,
)

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="Browser Task Agent")


@app.get("/health")
def health():
    connection = connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            result = cursor.fetchone()
    finally:
        connection.close()

    return {"status": "ok", "database": result["ok"]}


@app.get("/", response_class=HTMLResponse)
def order_list(request: Request, q: str = ""):
    orders = list_orders(query=q.strip())

    return templates.TemplateResponse(
        request=request,
        name="orders.html",
        context={
            "orders": orders,
            "query": q,
        },
    )
@app.get("/orders/{order_id}", response_class=HTMLResponse)
def order_detail(request: Request, order_id: str):
    try:
        order = get_order(order_id)
    except BusinessError as error:
        raise HTTPException(
            status_code=404,
            detail=error.message,
        ) from error

    return templates.TemplateResponse(
        request=request,
        name="order_detail.html",
        context={"order": order},
    )
@app.get("/refunds/new", response_class=HTMLResponse)
def refund_form(request: Request, order_id: str):
    try:
        order = get_order(order_id)
    except BusinessError as error:
        raise HTTPException(
            status_code=404,
            detail=error.message,
        ) from error

    return templates.TemplateResponse(
        request=request,
        name="refund_form.html",
        context={
            "order": order,
            "idempotency_key": str(uuid4()),
            "error": None,
        },
    )


@app.post("/refunds", response_class=HTMLResponse)
def create_refund(
    request: Request,
    order_id: str = Form(...),
    reason: str = Form(...),
    idempotency_key: str = Form(...),
):
    try:
        refund = create_refund_request(
            order_id=order_id,
            reason=reason,
            idempotency_key=idempotency_key,
        )
    except BusinessError as error:
        order = get_order(order_id)
        return templates.TemplateResponse(
            request=request,
            name="refund_form.html",
            context={
                "order": order,
                "idempotency_key": idempotency_key,
                "error": error.message,
            },
            status_code=400,
        )

    return RedirectResponse(
        url=f"/refunds/{refund['id']}",
        status_code=303,
    )


@app.get("/refunds/{refund_id}", response_class=HTMLResponse)
def refund_detail(request: Request, refund_id: int):
    try:
        refund = get_refund(refund_id)
    except BusinessError as error:
        raise HTTPException(
            status_code=404,
            detail=error.message,
        ) from error

    return templates.TemplateResponse(
        request=request,
        name="refund_detail.html",
        context={"refund": refund},
    )
def require_admin(admin_key: str | None):
    expected = load_settings().admin_api_key

    if (
        not expected
        or not admin_key
        or not compare_digest(expected, admin_key)
    ):
        raise HTTPException(
            status_code=403,
            detail="管理员权限不足",
        )


@app.post("/control/refunds/{refund_id}/approve")
def control_approve(
    refund_id: int,
    x_admin_key: str | None = Header(default=None),
):
    require_admin(x_admin_key)
    return approve_refund(refund_id)


@app.post("/control/refunds/{refund_id}/reject")
def control_reject(
    refund_id: int,
    x_admin_key: str | None = Header(default=None),
):
    require_admin(x_admin_key)
    return reject_refund(refund_id)
@app.get(
    "/refunds/{refund_id}/execute",
    response_class=HTMLResponse,
)
def refund_execute_form(request: Request, refund_id: int):
    try:
        refund = get_refund(refund_id)
    except BusinessError as error:
        raise HTTPException(
            status_code=404,
            detail=error.message,
        ) from error

    if refund["status"] != "approved":
        raise HTTPException(
            status_code=409,
            detail="退款申请尚未通过审批",
        )

    return templates.TemplateResponse(
        request=request,
        name="refund_execute.html",
        context={"refund": refund, "error": None},
    )


@app.post(
    "/refunds/{refund_id}/execute",
    response_class=HTMLResponse,
)
def refund_execute(
    request: Request,
    refund_id: int,
    approval_token: str = Form(...),
):
    try:
        execute_refund(refund_id, approval_token)
    except BusinessError as error:
        refund = get_refund(refund_id)
        return templates.TemplateResponse(
            request=request,
            name="refund_execute.html",
            context={"refund": refund, "error": error.message},
            status_code=400,
        )

    return RedirectResponse(
        url=f"/refunds/{refund_id}",
        status_code=303,
    )