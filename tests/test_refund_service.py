import uuid

import pytest

from app.service import (
    BusinessError,
    approve_refund,
    create_refund_request,
    execute_refund,
    get_order,
    reject_refund,
)


def make_request(
    test_database,
    order_id="ORD-1001",
):
    return create_refund_request(
        order_id=order_id,
        reason="客户申请退款",
        idempotency_key=str(uuid.uuid4()),
        database=test_database,
    )


def test_create_refund_request(test_database):
    refund = make_request(test_database)

    assert refund["status"] == "pending_approval"
    assert float(refund["amount"]) == 128.0


def test_idempotent_create_request(test_database):
    idempotency_key = str(uuid.uuid4())

    first = create_refund_request(
        order_id="ORD-1001",
        reason="重复提交测试",
        idempotency_key=idempotency_key,
        database=test_database,
    )

    second = create_refund_request(
        order_id="ORD-1001",
        reason="重复提交测试",
        idempotency_key=idempotency_key,
        database=test_database,
    )

    assert first["id"] == second["id"]


def test_refunded_order_is_rejected(test_database):
    with pytest.raises(BusinessError) as error:
        make_request(test_database, "ORD-1002")

    assert error.value.code == "ORDER_NOT_REFUNDABLE"


def test_large_refund_is_capped_at_500(test_database):
    refund = make_request(test_database, "ORD-1003")
    assert float(refund["amount"]) == 500.0


def test_approve_and_execute_only_once(test_database):
    refund = make_request(test_database)

    approval = approve_refund(
        refund["id"],
        database=test_database,
    )

    first = execute_refund(
        refund["id"],
        approval["approval_token"],
        database=test_database,
    )

    second = execute_refund(
        refund["id"],
        approval["approval_token"],
        database=test_database,
    )

    assert first["already_executed"] is False
    assert second["already_executed"] is True

    order = get_order(
        "ORD-1001",
        database=test_database,
    )

    assert order["status"] == "refunded"
    assert float(order["refunded_amount"]) == 128.0


def test_rejected_refund_cannot_execute(test_database):
    refund = make_request(test_database)

    reject_refund(
        refund["id"],
        database=test_database,
    )

    with pytest.raises(BusinessError) as error:
        execute_refund(
            refund["id"],
            "invalid-token",
            database=test_database,
        )

    assert error.value.code == "APPROVAL_REQUIRED"