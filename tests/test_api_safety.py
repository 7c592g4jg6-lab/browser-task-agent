import uuid

from fastapi.testclient import TestClient

from app import main
from app.config import load_settings
from app.service import approve_refund, create_refund_request


client = TestClient(main.app)


def test_approval_requires_admin_key():
    response = client.post("/control/refunds/1/approve")
    assert response.status_code == 403


def test_approval_and_execute_through_http(monkeypatch):
    settings = load_settings()

    monkeypatch.setenv(
        "MYSQL_DATABASE",
        settings.mysql_test_database,
    )

    refund = create_refund_request(
        order_id="ORD-1001",
        reason="API 安全测试",
        idempotency_key=str(uuid.uuid4()),
        database=settings.mysql_test_database,
    )

    approval_response = client.post(
        f"/control/refunds/{refund['id']}/approve",
        headers={
            "X-Admin-Key": settings.admin_api_key,
        },
    )

    assert approval_response.status_code == 200
    token = approval_response.json()["approval_token"]

    execute_response = client.post(
        f"/refunds/{refund['id']}/execute",
        data={"approval_token": token},
        follow_redirects=False,
    )

    assert execute_response.status_code == 303
    assert execute_response.headers["location"] == (
        f"/refunds/{refund['id']}"
    )


def test_wrong_approval_token_is_rejected(monkeypatch):
    settings = load_settings()

    monkeypatch.setenv(
        "MYSQL_DATABASE",
        settings.mysql_test_database,
    )

    refund = create_refund_request(
        order_id="ORD-1005",
        reason="错误 Token 测试",
        idempotency_key=str(uuid.uuid4()),
        database=settings.mysql_test_database,
    )

    approve_refund(
        refund["id"],
        database=settings.mysql_test_database,
    )

    response = client.post(
        f"/refunds/{refund['id']}/execute",
        data={"approval_token": "wrong-token"},
        follow_redirects=False,
    )

    assert response.status_code == 400
    assert "审批 Token 不正确" in response.text