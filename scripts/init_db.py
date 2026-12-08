import sys
from pathlib import Path

from app.config import load_settings
from app.db import connect, transaction


ROOT = Path(__file__).resolve().parent.parent


def load_statements(path):
    sql = path.read_text(encoding="utf-8")
    return [
        statement.strip()
        for statement in sql.split(";")
        if statement.strip()
    ]


def main():
    settings = load_settings()

    # 命令行带 --test 时连接 agent_browser_task_test
    use_test_database = "--test" in sys.argv

    database = (
        settings.mysql_test_database
        if use_test_database
        else settings.mysql_database
    )

    print("正在初始化数据库：", database)

    # 关键变化：把 database 明确传给 connect()
    connection = connect(database=database)

    try:
        with transaction(connection):
            with connection.cursor() as cursor:
                schema_path = ROOT / "schema.sql"
                seed_path = ROOT / "seed.sql"

                for statement in load_statements(schema_path):
                    cursor.execute(statement)

                for statement in load_statements(seed_path):
                    cursor.execute(statement)

        print("数据库表结构初始化完成")
        print("测试订单已写入")
    finally:
        connection.close()


if __name__ == "__main__":
    main()