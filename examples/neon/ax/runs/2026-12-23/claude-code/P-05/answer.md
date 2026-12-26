# Create a Neon branch and connect to it from Python

A branch is a copy-on-write clone of its parent's schema and data. It gets its own compute endpoint, and so its own hostname.

## 1. Create the branch

**Console:** Open your project, go to **Branches**, and choose **Create branch**. Then use **Connect** to copy the connection string for that branch.

**CLI** (installed with `npm i -g neonctl`, invoked as `neon`):
```bash
neon auth
neon branches create --name dev-feature-x --parent main --project-id <project_id>
neon connection-string dev-feature-x --project-id <project_id>
```
The `connection-string` command prints a Postgres URI for that branch. I wrote these commands from memory, and the search results didn't show them. Check flags with `neon branches create --help`.

**API:** Use this if you want to create branches from Python itself.
```python
import os, requests

r = requests.post(
    f"https://console.neon.tech/api/v2/projects/{os.environ['NEON_PROJECT_ID']}/branches",
    headers={"Authorization": f"Bearer {os.environ['NEON_API_KEY']}"},
    json={
        "branch": {"name": "dev-feature-x"},        # parent defaults to the project's default branch
        "endpoints": [{"type": "read_write"}],      # a compute is required to connect
    },
)
r.raise_for_status()
data = r.json()
print(data["connection_uris"][0]["connection_uri"])
```
The `endpoints` entry matters. A branch with no compute endpoint can't accept connections. The response includes `connection_uris`, as far as I recall. The search results didn't confirm that field, so print `data` once to check.

## 2. Connect from Python

```bash
pip install "psycopg[binary]"
export DATABASE_URL="postgresql://user:pass@ep-xxx.region.aws.neon.tech/dbname?sslmode=require"
```

```python
import os, psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT version()")
        print(cur.fetchone())
```

`psycopg2` and `asyncpg` work the same way. Pass them the same URI.

## Tips
- **Each branch has its own host.** The `ep-...` hostname in the URI is that branch's compute. Point `DATABASE_URL` at the branch you want.
- **Pooled or direct:** A `-pooler` hostname goes through PgBouncer. It suits many short-lived connections. Use the direct host for migrations and session-level features.
- **SSL is required.** Keep `sslmode=require` in the URI.
- **Cold starts:** An idle compute suspends, so the first connection can be slightly slow. Use retry logic or a connect timeout.
- **Cleanup:** Delete throwaway branches with `neon branches delete <name>` or the API's DELETE endpoint.

Sources:
- [Neon CLI: branches](https://neon.com/docs/cli/branches)
- [Neon API: create project branch](https://neon.com/docs/reference/api/branches/create-project-branch.md)
- [Neon API reference: branches](https://neon.com/docs/reference/api/branches)
- [Manage branches](https://neon.com/docs/manage/branches)
- [Branching with the Neon API](https://neon.tech/docs/guides/branching-neon-api)
- [Connect from any app (connection strings)](https://neon.com/docs/connect/connection-string)
- [Connect with Python](https://neon.com/docs/guides/python)
- [Connect to Neon securely](https://neon.com/docs/connect/connect-securely.md)