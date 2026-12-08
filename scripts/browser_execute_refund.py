import asyncio
import json
import os
import sys
from pathlib import Path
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
    refund_id = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    approval_path = Path(
        f"data/approvals/refund-{refund_id}.json"
    )

    if not approval_path.exists():
        raise SystemExit(
            f"请先生成审批文件：{approval_path}"
        )

    approval = json.loads(
        approval_path.read_text(encoding="utf-8")
    )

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
        f"执行已审批退款申请 #{refund_id}",
    )

    agent = Agent(
        task=(
            f"打开 http://127.0.0.1:8100/refunds/{refund_id}/execute。"
            "确认页面显示审批已通过后，"
            "在“一次性审批 Token”输入框中调用 "
            "type_secret('approval_token') 填写审批 Token。"
            "点击“确认执行退款”，"
            "然后读取最终退款状态和订单状态。"
            "不要尝试批准或拒绝退款。"
        ),
        llm=llm,
        browser=browser,
        judge=False,
        sensitive_data={
            "http://127.0.0.1": {
                "approval_token": approval["approval_token"],
            }
        },
        extend_system_message=(
            "只能执行已经人工批准的退款申请。"
            "审批 Token 必须通过 type_secret 使用，不能输出到回答中。"
        ),
    )

    try:
        result = await agent.run(
            max_steps=25,
            timeout=300,
        )

        summary = {
            "status": result.status,
            "success": result.success,
            "text": result.text,
            "steps": result.steps,
            "duration_s": result.duration_s,
            "usage": dict(result.usage),
            "cost_usd": result.cost_usd,
            "error": result.error,
            "message_count": len(result.messages),
            "refund_id": refund_id,
        }

        add_agent_step(
            run_id,
            step_index=1,
            action="browser_refund_execution_summary",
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