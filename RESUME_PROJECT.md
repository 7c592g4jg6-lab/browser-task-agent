# 简历项目条目

## 受控网页任务 Agent｜个人项目

**技术栈：** Python、Browser Use、DeepSeek、FastAPI、MySQL、SQL、
pytest、Chromium、Tool Calling、Trace

- 基于 Browser Use 二次开发受控网页任务 Agent，使用本地 Chromium 完成
  订单读取、退款申请和审批后执行，并通过域名白名单限制访问范围。
- 使用 FastAPI 与 MySQL 实现退款状态机，结合管理员密钥、一次性审批
  Token、`SELECT ... FOR UPDATE` 和唯一幂等键，防止越权与重复退款。
- 编写 9 个 MySQL/API 安全测试；验证只读查询、待审批申请、人工审批、
  正确执行、错误 Token 拒绝及重复执行不重复扣款。

**GitHub：** 待创建

## 更短版本

- 基于 Browser Use 和 DeepSeek 构建受控网页任务 Agent，完成订单读取、
  退款申请和人工审批后的退款执行。
- 设计 MySQL 退款状态机，实现管理员鉴权、一次性审批 Token、行锁与
  幂等执行，避免模型越权和重复资金操作。
- 建立 9 个自动化安全测试与 Browser Use Trace，记录步骤、Token 用量、
  延迟和执行结果。

## 面试注意

- 写成“基于 Browser Use 二次开发”，不要声称参与上游开发。
- 当前是本地模拟订单系统，不是生产业务。
- 不要声称本项目使用 LangChain 或 LangGraph。
- 当前 Browser Use 端到端用例数量较少，不要把局部成功率包装成通用指标。

