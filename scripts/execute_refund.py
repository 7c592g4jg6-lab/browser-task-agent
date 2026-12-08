import json
import sys
from pathlib import Path

import httpx

from app.service import get_order, get_refund


if len(sys.argv) != 2:
    raise SystemExit("用法：python -m scripts.execute_refund 退款ID")

refund_id = int(sys.argv[1])
approval_path = Path(
    f"data/approvals/refund-{refund_id}.json"
)

if not approval_path.exists():
    raise SystemExit(f"审批文件不存在：{approval_path}")

approval = json.loads(
    approval_path.read_text(encoding="utf-8")
)

response = httpx.post(
    f"http://127.0.0.1:8100/refunds/{refund_id}/execute",
    data={"approval_token": approval["approval_token"]},
    follow_redirects=False,
    timeout=30,
)

print("HTTP 状态：", response.status_code)
print("跳转地址：", response.headers.get("location"))

refund = get_refund(refund_id)
order = get_order(refund["order_id"])

print("退款状态：", refund["status"])
print("订单状态：", order["status"])
print("已退款金额：", order["refunded_amount"])