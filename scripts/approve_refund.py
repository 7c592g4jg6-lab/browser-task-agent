import json
import sys
from pathlib import Path

import httpx

from app.config import load_settings


if len(sys.argv) != 2:
    raise SystemExit("用法：python -m scripts.approve_refund 退款ID")

refund_id = int(sys.argv[1])
settings = load_settings()

if not settings.admin_api_key:
    raise SystemExit("ADMIN_API_KEY 未配置")

response = httpx.post(
    f"http://127.0.0.1:8100/control/refunds/{refund_id}/approve",
    headers={"X-Admin-Key": settings.admin_api_key},
    timeout=30,
)

response.raise_for_status()
approval = response.json()

output_dir = Path("data/approvals")
output_dir.mkdir(parents=True, exist_ok=True)
output_path = output_dir / f"refund-{refund_id}.json"
output_path.write_text(
    json.dumps(approval, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print("审批完成")
print("退款申请：", refund_id)
print("有效期：", approval["expires_at"])
print("审批文件：", output_path)
print("Token 未打印，请勿把审批文件提交到 Git")