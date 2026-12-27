# Draft: operation statuses table for /docs/manage/operations

Statuses come from [API key concepts](https://neon.com/docs/reference/api-rate-limiting) (scheduling, running, finished, failed, cancelling, cancelled, skipped). Which ones are failures is for the docs team to confirm; the grouping below is a proposal.

| Status | What a script should do |
|---|---|
| `scheduling`, `running`, `cancelling` | Keep waiting |
| `finished` | Continue |
| `skipped` | Continue: the operation was not needed (confirm wording) |
| `failed`, `cancelled` | Stop and report an error |

Polling loop (Python):

```python
import os, time, requests

API = "https://console.neon.tech/api/v2"
H = {"Authorization": f"Bearer {os.environ['NEON_API_KEY']}"}

def wait(project_id, operation_ids, timeout=300):
    deadline = time.time() + timeout
    pending = set(operation_ids)
    while pending:
        if time.time() > deadline:
            raise TimeoutError(f"operations still pending: {pending}")
        for op_id in list(pending):
            r = requests.get(f"{API}/projects/{project_id}/operations/{op_id}", headers=H)
            r.raise_for_status()
            status = r.json()["operation"]["status"]
            if status in ("finished", "skipped"):
                pending.discard(op_id)
            elif status in ("failed", "cancelled"):
                raise RuntimeError(f"operation {op_id} {status}")
        time.sleep(2)
```

Not run: the response shape `operation.status` should be checked against the reference page before publishing.
