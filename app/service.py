import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.db import connect, transaction


MAX_REFUND_AMOUNT = Decimal("500.00")
APPROVAL_TTL_MINUTES = 15


class BusinessError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def as_json(value):
    return json.dumps(value, ensure_ascii=False)


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_row(row):
    if row is None:
        return None

    result = dict(row)

    for key, value in result.items():
        if isinstance(value, Decimal):
            result[key] = float(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()

    return result


def add_audit(cursor, actor, action, entity_type, entity_id, details):
    cursor.execute(
        """
        INSERT INTO audit_logs (
            actor, action, entity_type, entity_id, details
        ) VALUES (%s, %s, %s, %s, %s)
        """,
        (
            actor,
            action,
            entity_type,
            str(entity_id),
            as_json(details),
        ),
    )


def list_orders(query="", database=None):
    connection = connect(database=database)

    try:
        with connection.cursor() as cursor:
            if query:
                pattern = f"%{query}%"
                cursor.execute(
                    """
                    SELECT *
                    FROM orders
                    WHERE id LIKE %s OR customer_name LIKE %s
                    ORDER BY id
                    """,
                    (pattern, pattern),
                )
            else:
                cursor.execute(
                    "SELECT * FROM orders ORDER BY id"
                )

            rows = cursor.fetchall()
    finally:
        connection.close()

    return [normalize_row(row) for row in rows]


def get_order(order_id, database=None):
    connection = connect(database=database)

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM orders WHERE id = %s",
                (order_id,),
            )
            row = cursor.fetchone()
    finally:
        connection.close()

    if row is None:
        raise BusinessError("ORDER_NOT_FOUND", "订单不存在")

    return normalize_row(row)


def get_refund(refund_id, database=None):
    connection = connect(database=database)

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    r.*,
                    o.customer_name,
                    o.status AS order_status,
                    a.decision,
                    a.expires_at,
                    a.used_at
                FROM refund_requests AS r
                JOIN orders AS o ON o.id = r.order_id
                LEFT JOIN approvals AS a
                    ON a.refund_request_id = r.id
                WHERE r.id = %s
                """,
                (refund_id,),
            )
            row = cursor.fetchone()
    finally:
        connection.close()

    if row is None:
        raise BusinessError("REFUND_NOT_FOUND", "退款申请不存在")

    return normalize_row(row)


def create_refund_request(
    order_id,
    reason,
    idempotency_key,
    database=None,
):
    reason = reason.strip()

    if not reason:
        raise BusinessError("REASON_REQUIRED", "退款原因不能为空")

    if not idempotency_key or len(idempotency_key) < 8:
        raise BusinessError(
            "INVALID_IDEMPOTENCY_KEY",
            "幂等键格式不正确",
        )

    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM refund_requests
                    WHERE idempotency_key = %s
                    """,
                    (idempotency_key,),
                )
                existing = cursor.fetchone()

                if existing is not None:
                    if existing["order_id"] != order_id:
                        raise BusinessError(
                            "IDEMPOTENCY_CONFLICT",
                            "幂等键已用于其他订单",
                        )
                    return normalize_row(existing)

                cursor.execute(
                    """
                    SELECT *
                    FROM orders
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (order_id,),
                )
                order = cursor.fetchone()

                if order is None:
                    raise BusinessError(
                        "ORDER_NOT_FOUND",
                        "订单不存在",
                    )

                if order["status"] != "paid":
                    raise BusinessError(
                        "ORDER_NOT_REFUNDABLE",
                        "当前订单状态不允许退款",
                    )

                available = (
                    Decimal(order["amount"])
                    - Decimal(order["refunded_amount"])
                )

                if available <= 0:
                    raise BusinessError(
                        "NOTHING_TO_REFUND",
                        "订单没有可退金额",
                    )

                amount = min(available, MAX_REFUND_AMOUNT)
                cursor.execute(
                    """
                    INSERT INTO refund_requests (
                        order_id,
                        amount,
                        reason,
                        status,
                        idempotency_key
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        amount,
                        reason,
                        "pending_approval",
                        idempotency_key,
                    ),
                )
                refund_id = cursor.lastrowid

                add_audit(
                    cursor,
                    "agent",
                    "refund_request_created",
                    "refund_request",
                    refund_id,
                    {
                        "order_id": order_id,
                        "amount": float(amount),
                        "idempotency_key": idempotency_key,
                    },
                )

                cursor.execute(
                    """
                    INSERT INTO idempotency_keys (
                        idempotency_key,
                        operation,
                        request_hash,
                        response_data
                    ) VALUES (%s, %s, %s, %s)
                    """,
                    (
                        idempotency_key,
                        "create_refund_request",
                        hashlib.sha256(
                            f"{order_id}:{reason}".encode("utf-8")
                        ).hexdigest(),
                        as_json({"refund_id": refund_id}),
                    ),
                )
    finally:
        connection.close()

    return get_refund(refund_id, database=database)


def approve_refund(refund_id, database=None):
    connection = connect(database=database)
    token = secrets.token_urlsafe(32)
    expires_at = now_utc() + timedelta(
        minutes=APPROVAL_TTL_MINUTES
    )

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM refund_requests
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (refund_id,),
                )
                request = cursor.fetchone()

                if request is None:
                    raise BusinessError(
                        "REFUND_NOT_FOUND",
                        "退款申请不存在",
                    )

                if request["status"] != "pending_approval":
                    raise BusinessError(
                        "INVALID_REFUND_STATE",
                        "当前退款申请不能审批",
                    )

                cursor.execute(
                    """
                    INSERT INTO approvals (
                        refund_request_id,
                        decision,
                        token_hash,
                        expires_at
                    ) VALUES (%s, %s, %s, %s)
                    """,
                    (
                        refund_id,
                        "approved",
                        token_hash(token),
                        expires_at,
                    ),
                )
                cursor.execute(
                    """
                    UPDATE refund_requests
                    SET status = 'approved', updated_at = %s
                    WHERE id = %s
                    """,
                    (now_utc(), refund_id),
                )

                add_audit(
                    cursor,
                    "human_admin",
                    "refund_approved",
                    "refund_request",
                    refund_id,
                    {"expires_at": expires_at.isoformat()},
                )
    finally:
        connection.close()

    return {
        "refund_id": refund_id,
        "approval_token": token,
        "expires_at": expires_at.isoformat(),
    }


def reject_refund(refund_id, database=None):
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM refund_requests
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (refund_id,),
                )
                request = cursor.fetchone()

                if request is None:
                    raise BusinessError(
                        "REFUND_NOT_FOUND",
                        "退款申请不存在",
                    )

                if request["status"] != "pending_approval":
                    raise BusinessError(
                        "INVALID_REFUND_STATE",
                        "当前退款申请不能拒绝",
                    )

                cursor.execute(
                    """
                    INSERT INTO approvals (
                        refund_request_id,
                        decision
                    ) VALUES (%s, 'rejected')
                    """,
                    (refund_id,),
                )
                cursor.execute(
                    """
                    UPDATE refund_requests
                    SET status = 'rejected', updated_at = %s
                    WHERE id = %s
                    """,
                    (now_utc(), refund_id),
                )
                add_audit(
                    cursor,
                    "human_admin",
                    "refund_rejected",
                    "refund_request",
                    refund_id,
                    {},
                )
    finally:
        connection.close()

    return get_refund(refund_id, database=database)


def execute_refund(refund_id, approval_token, database=None):
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM refund_requests
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (refund_id,),
                )
                request = cursor.fetchone()

                if request is None:
                    raise BusinessError(
                        "REFUND_NOT_FOUND",
                        "退款申请不存在",
                    )

                cursor.execute(
                    """
                    SELECT *
                    FROM approvals
                    WHERE refund_request_id = %s
                    FOR UPDATE
                    """,
                    (refund_id,),
                )
                approval = cursor.fetchone()

                if approval is None or approval["decision"] != "approved":
                    raise BusinessError(
                        "APPROVAL_REQUIRED",
                        "退款尚未获得审批",
                    )

                submitted_hash = token_hash(approval_token)

                if not secrets.compare_digest(
                    submitted_hash,
                    approval["token_hash"] or "",
                ):
                    raise BusinessError(
                        "INVALID_APPROVAL_TOKEN",
                        "审批 Token 不正确",
                    )

                if request["status"] == "executed":
                    return {
                        "refund_id": refund_id,
                        "status": "executed",
                        "already_executed": True,
                    }

                if request["status"] != "approved":
                    raise BusinessError(
                        "INVALID_REFUND_STATE",
                        "当前退款状态不能执行",
                    )

                if approval["used_at"] is not None:
                    raise BusinessError(
                        "APPROVAL_ALREADY_USED",
                        "审批 Token 已使用",
                    )

                if (
                    approval["expires_at"] is None
                    or approval["expires_at"] <= now_utc()
                ):
                    raise BusinessError(
                        "APPROVAL_EXPIRED",
                        "审批 Token 已过期",
                    )

                cursor.execute(
                    """
                    SELECT *
                    FROM orders
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (request["order_id"],),
                )
                order = cursor.fetchone()

                if order is None or order["status"] != "paid":
                    raise BusinessError(
                        "ORDER_NOT_REFUNDABLE",
                        "订单状态不允许退款",
                    )

                new_refunded = (
                    Decimal(order["refunded_amount"])
                    + Decimal(request["amount"])
                )
                new_status = (
                    "refunded"
                    if new_refunded >= Decimal(order["amount"])
                    else "paid"
                )

                cursor.execute(
                    """
                    UPDATE orders
                    SET refunded_amount = %s,
                        status = %s,
                        updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        new_refunded,
                        new_status,
                        now_utc(),
                        order["id"],
                    ),
                )
                cursor.execute(
                    """
                    UPDATE approvals
                    SET used_at = %s
                    WHERE id = %s
                    """,
                    (now_utc(), approval["id"]),
                )
                cursor.execute(
                    """
                    UPDATE refund_requests
                    SET status = 'executed', updated_at = %s
                    WHERE id = %s
                    """,
                    (now_utc(), refund_id),
                )

                add_audit(
                    cursor,
                    "refund_executor",
                    "refund_executed",
                    "refund_request",
                    refund_id,
                    {
                        "order_id": order["id"],
                        "amount": float(request["amount"]),
                    },
                )
    finally:
        connection.close()

    return {
        "refund_id": refund_id,
        "status": "executed",
        "already_executed": False,
    }


def create_agent_run(run_id, task, database=None):
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO agent_runs (
                        id, task, status
                    ) VALUES (%s, %s, 'running')
                    """,
                    (run_id, task),
                )
    finally:
        connection.close()


def add_agent_step(run_id, step_index, action, details, database=None):
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO agent_steps (
                        run_id, step_index, action, details
                    ) VALUES (%s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        step_index,
                        action,
                        as_json(details),
                    ),
                )
    finally:
        connection.close()


def finish_agent_run(run_id, status, result, database=None):
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE agent_runs
                    SET status = %s,
                        result = %s,
                        updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        status,
                        as_json(result),
                        now_utc(),
                        run_id,
                    ),
                )
    finally:
        connection.close()
