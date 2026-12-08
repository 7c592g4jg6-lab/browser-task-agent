import asyncio
import os
from uuid import uuid4

from browser_use import Agent, Browser, ChatOpenAI
from dotenv import load_dotenv

from app.service import (
    add_agent_step,
    create_agent_run,
    finish_agent_run,
)


load_dotenv()


async def main():
    api_key = os.getenv("LLM_API_KEY", "")
    base_url = os.getenv(
        "LLM_BASE_URL",
        "https://api.deepseek.com",
    )
    model = os.getenv("LLM_MODEL", "deepseek-chat")

    if not api_key:
        raise SystemExit("LLM_API_KEY 未配置")

    llm = ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
    )

    browser = Browser(
        "chromium",
        headless=False,
        allowed_domains=["127.0.0.1"],
    )

    run_id = str(uuid4())
    create_agent_run(
        run_id,
        "读取订单 ORD-1001，不执行任何写操作",
    )

    agent = Agent(
        task=(
            "打开 http://127.0.0.1:8100/orders/ORD-1001，"
            "读取订单号、客户名称、订单金额、已退款金额和订单状态。"
            "只读取页面信息，不要点击申请退款，不要修改任何数据。"
            "最后用一个简短列表报告结果。"
        ),
        llm=llm,
        browser=browser,
        judge=False,
        extend_system_message=(
            "这是一个只读测试。"
            "禁止点击退款、审批、执行或任何写操作。"
        ),
    )

    try:
        result = await agent.run(
            max_steps=20,
            timeout=300,
        )

        usage = dict(result.usage)

        summary = {
            "status": result.status,
            "success": result.success,
            "text": result.text,
            "steps": result.steps,
            "duration_s": result.duration_s,
            "usage": usage,
            "cost_usd": result.cost_usd,
            "error": result.error,
            "message_count": len(result.messages),
        }

        add_agent_step(
            run_id,
            step_index=1,
            action="browser_agent_summary",
            details=summary,
        )

        finish_agent_run(
            run_id,
            status=result.status,
            result=summary,
        )

        print("运行 ID：", run_id)
        print("\n=== Agent 结果 ===")
        print(result)

    except Exception as error:
        finish_agent_run(
            run_id,
            status="error",
            result={
                "error_type": type(error).__name__,
                "error": str(error),
            },
        )
        raise

    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())