from pathlib import Path

import pytest

from app.config import load_settings
from app.db import connect, transaction


ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def test_database():
    # 所有测试只能使用 .env 中配置的测试库
    return load_settings().mysql_test_database


@pytest.fixture(autouse=True)
def reset_test_data(test_database):
    # 每个测试开始前都会恢复固定的订单数据
    connection = connect(database=test_database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                # 按外键依赖顺序删除
                cursor.execute("DELETE FROM agent_steps")
                cursor.execute("DELETE FROM agent_runs")
                cursor.execute("DELETE FROM audit_logs")
                cursor.execute("DELETE FROM idempotency_keys")
                cursor.execute("DELETE FROM approvals")
                cursor.execute("DELETE FROM refund_requests")
                cursor.execute("DELETE FROM orders")

                seed_sql = (ROOT / "seed.sql").read_text(
                    encoding="utf-8"
                )

                for statement in seed_sql.split(";"):
                    statement = statement.strip()
                    if statement:
                        cursor.execute(statement)
    finally:
        connection.close()

    yield