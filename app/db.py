from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from app.config import load_settings


def connect(database=None, autocommit=False):
    settings = load_settings()

    if not settings.mysql_host:
        raise RuntimeError("MYSQL_HOST 未配置")

    if not settings.mysql_user:
        raise RuntimeError("MYSQL_USER 未配置")

    if not settings.mysql_password:
        raise RuntimeError("MYSQL_PASSWORD 未配置")

    return pymysql.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        database=database or settings.mysql_database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=autocommit,
    )


@contextmanager
def transaction(connection):
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise

