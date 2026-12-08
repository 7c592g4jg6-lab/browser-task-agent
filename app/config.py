import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    mysql_host: str
    mysql_port: int
    mysql_database: str
    mysql_test_database: str
    mysql_user: str
    mysql_password: str
    admin_api_key: str
    web_host: str
    web_port: int


def load_settings() -> Settings:
    return Settings(
        mysql_host=os.getenv("MYSQL_HOST", ""),
        mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
        mysql_database=os.getenv(
            "MYSQL_DATABASE",
            "agent_browser_task",
        ),
        mysql_test_database=os.getenv(
            "MYSQL_TEST_DATABASE",
            "agent_browser_task_test",
        ),
        mysql_user=os.getenv("MYSQL_USER", ""),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        admin_api_key=os.getenv("ADMIN_API_KEY", ""),
        web_host=os.getenv("WEB_HOST", "127.0.0.1"),
        web_port=int(os.getenv("WEB_PORT", "8100")),
    )

