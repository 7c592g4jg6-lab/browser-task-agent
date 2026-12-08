# Browser Task Agent

基于 [Browser Use](https://github.com/browser-use/browser-use) 二次开发的
受控网页任务 Agent。

项目使用本地模拟订单后台代替真实业务系统，重点展示浏览器观察、受控写
操作、人工审批、一次性 Token、MySQL 事务、幂等执行和 Trace。

## Architecture

```text
Browser Use + DeepSeek
  -> local Chromium
  -> FastAPI order admin at 127.0.0.1:8100
  -> MySQL business database

Human approval
  -> admin-only control API
  -> one-time approval token

Browser Agent
  -> creates refund request
  -> waits for approval
  -> executes only once
```

## Features

- Browser Use `1.0.9`
- DeepSeek through an OpenAI-compatible interface
- local Chromium with `allowed_domains=["127.0.0.1"]`
- FastAPI order-management website
- MySQL development and test databases
- dedicated non-root application account
- browser read-only order lookup
- Agent-created refund request
- admin-only human approval
- one-time approval token
- idempotent refund execution
- SQL transactions and `SELECT ... FOR UPDATE`
- Agent run and step records
- 9 MySQL and FastAPI safety tests

## Business Flow

```text
Agent reads order
  -> creates a pending refund request
  -> stops

Human reviews
  -> approve or reject
  -> receives a one-time token

Agent resumes
  -> enters the token through sensitive-data handling
  -> executes the refund
  -> repeated execution returns the existing success
```

## MySQL

Create two databases and a dedicated account:

```sql
CREATE DATABASE agent_browser_task
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE DATABASE agent_browser_task_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'agent_app'@'%'
IDENTIFIED BY 'your-strong-password';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, INDEX, DROP, REFERENCES
ON agent_browser_task.*
TO 'agent_app'@'%';

GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, INDEX, DROP, REFERENCES
ON agent_browser_task_test.*
TO 'agent_app'@'%';

FLUSH PRIVILEGES;
```

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Fill the MySQL password and local `ADMIN_API_KEY` in `.env`.

Initialize the development database:

```powershell
python -m scripts.init_db
```

Initialize the isolated test database:

```powershell
python -m scripts.init_db --test
```

Start the web application:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8100 --reload
```

Open:

```text
http://127.0.0.1:8100/
```

## Browser Use

Add the DeepSeek settings to `.env`:

```text
LLM_API_KEY=your-deepseek-key
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```

Install the local Chromium:

```powershell
browser-use install
browser-use --doctor
```

Read-only order lookup:

```powershell
python -m scripts.browser_order_lookup
```

Create a pending refund request:

```powershell
python -m scripts.browser_prepare_refund
```

Approve the request with the admin-only script:

```powershell
python -m scripts.approve_refund 3
```

Execute the approved refund:

```powershell
python -m scripts.browser_execute_refund 3
```

## Verification

```powershell
python -m pytest tests -v
```

Current result:

```text
9 passed
```

Verified browser flows:

```text
Read-only order lookup: success
Create pending refund request: success
Admin approval plus browser execution: success
Repeated execution did not change the refunded amount
```

Sample Browser Use results:

```text
Order lookup: 5 model requests, 6.3 s
Prepare refund: 9 model requests, 10.1 s
Execute approved refund: 7 model requests, 10.5 s
```

## Safety Decisions

- The browser is restricted to `127.0.0.1`.
- The Agent may create a refund request but cannot approve it.
- Admin approval uses a separate `X-Admin-Key`.
- Approval tokens are one-time, hashed in MySQL and expire after 15 minutes.
- Browser Use receives the token only through `sensitive_data`.
- Refund execution locks the request and order rows.
- Repeating an executed refund returns the existing result.
- Rejected, expired and invalid tokens cannot execute.

## Limitations

- This uses a local mock order website, not a production admin system.
- Only one business flow is implemented.
- The test database is on a shared remote MySQL instance.
- Browser Use cross-site scenarios are intentionally excluded.
- The browser validation set is small and not a public benchmark.
- The Agent uses `deepseek-chat`; model capabilities may change over time.

## Third-Party Attribution

This is independent secondary development. It does not represent an
upstream Browser Use contribution. See `THIRD_PARTY_NOTICES.md`.


