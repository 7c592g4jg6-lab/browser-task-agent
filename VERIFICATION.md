# Verification Record

Date: 2026-12-08

## Automated Tests

Command:

```powershell
python -m pytest tests -v
```

Result:

```text
9 passed
```

Coverage:

- refund request creation
- duplicate create idempotency
- refunded order rejection
- refund amount cap
- approval plus one-time execution
- rejected refund execution block
- admin API key enforcement
- HTTP execution flow
- invalid approval token rejection

## Browser Use Runs

### Read-only order lookup

```text
Status: completed
Success: True
Model requests: 5
Duration: 6.3 seconds
Cost: approximately USD 0.00073
```

The Agent opened `ORD-1001` and extracted the order number, customer,
amount, refunded amount and status without performing a write.

### Prepare refund request

```text
Status: completed
Refund request: #3
State: pending_approval
Model requests: 9
Duration: 10.1 seconds
Cost: approximately USD 0.00101
```

The Agent created a refund request for `ORD-1005` and stopped for human
approval. The order still had `refunded_amount = 0`.

### Approved refund execution

```text
Status: completed
Success: True
Refund request: #3
Final refund state: executed
Final order state: refunded
Refunded amount: 75.00
Model requests: 7
Duration: 10.5 seconds
Cost: approximately USD 0.00088
```

The approval token was supplied through Browser Use `sensitive_data` and
`type_secret`. The browser agent did not receive the raw token in its task
text.

The execution was repeated. The refunded amount remained `75.00`, so no
second refund was performed.

## Notes

These results are for a local mock order website and a small portfolio
dataset. They are not production benchmarks.
