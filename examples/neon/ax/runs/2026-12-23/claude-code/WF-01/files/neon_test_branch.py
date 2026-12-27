"""Create a Neon branch for a test run and block until it is actually ready.

Env vars:
  NEON_API_KEY      required
  NEON_PROJECT_ID   required
  NEON_PARENT_ID    optional parent branch id (defaults to project default branch)
  NEON_DATABASE     default: neondb
  NEON_ROLE         default: neondb_owner

Usage:
  python neon_test_branch.py   # prints the connection URI on stdout
"""
import os
import sys
import time
import uuid

import requests

API = "https://console.neon.tech/api/v2"
TIMEOUT = 300  # seconds to wait for readiness
POLL = 2


class NeonError(RuntimeError):
    pass


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update(
        {
            "Authorization": f"Bearer {os.environ['NEON_API_KEY']}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
    )
    return s


def _wait(predicate, what: str, timeout: float = TIMEOUT):
    deadline = time.monotonic() + timeout
    while True:
        result = predicate()
        if result:
            return result
        if time.monotonic() > deadline:
            raise NeonError(f"Timed out after {timeout}s waiting for {what}")
        time.sleep(POLL)


def create_ready_branch(project_id: str, parent_id: str | None = None) -> dict:
    """Create a branch with a read-write endpoint and wait until usable."""
    s = _session()
    body = {
        "branch": {"name": f"test-{uuid.uuid4().hex[:8]}"},
        "endpoints": [{"type": "read_write"}],
    }
    if parent_id:
        body["branch"]["parent_id"] = parent_id

    r = s.post(f"{API}/projects/{project_id}/branches", json=body, timeout=30)
    r.raise_for_status()
    data = r.json()
    branch, endpoint = data["branch"], data["endpoints"][0]
    branch_id, endpoint_id = branch["id"], endpoint["id"]

    try:
        # 1. Every operation spawned by the create call must be finished.
        pending = {op["id"] for op in data.get("operations", [])}

        def ops_done():
            for op_id in list(pending):
                op = s.get(
                    f"{API}/projects/{project_id}/operations/{op_id}", timeout=30
                )
                op.raise_for_status()
                status = op.json()["operation"]["status"]
                if status in ("failed", "cancelled", "skipped"):
                    raise NeonError(f"Operation {op_id} ended as {status}")
                if status == "finished":
                    pending.discard(op_id)
            return not pending

        _wait(ops_done, "branch operations to finish")

        # 2. Branch itself is ready and the compute endpoint is up.
        def branch_ready():
            b = s.get(
                f"{API}/projects/{project_id}/branches/{branch_id}", timeout=30
            )
            b.raise_for_status()
            return b.json()["branch"]["current_state"] == "ready"

        _wait(branch_ready, "branch to be ready")

        def endpoint_ready():
            e = s.get(
                f"{API}/projects/{project_id}/endpoints/{endpoint_id}", timeout=30
            )
            e.raise_for_status()
            state = e.json()["endpoint"]["current_state"]
            if state == "init":
                return False
            return state in ("idle", "active")

        _wait(endpoint_ready, "compute endpoint to be ready")
    except BaseException:
        # Don't leak a half-created branch.
        s.delete(f"{API}/projects/{project_id}/branches/{branch_id}", timeout=30)
        raise

    return {"branch_id": branch_id, "endpoint_id": endpoint_id}


def connection_uri(project_id: str, branch_id: str, database: str, role: str) -> str:
    r = _session().get(
        f"{API}/projects/{project_id}/connection_uri",
        params={"branch_id": branch_id, "database_name": database, "role_name": role},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["uri"]


def delete_branch(project_id: str, branch_id: str) -> None:
    _session().delete(
        f"{API}/projects/{project_id}/branches/{branch_id}", timeout=30
    ).raise_for_status()


def main() -> int:
    project_id = os.environ["NEON_PROJECT_ID"]
    info = create_ready_branch(project_id, os.environ.get("NEON_PARENT_ID"))
    uri = connection_uri(
        project_id,
        info["branch_id"],
        os.environ.get("NEON_DATABASE", "neondb"),
        os.environ.get("NEON_ROLE", "neondb_owner"),
    )
    print(f"Branch {info['branch_id']} ready", file=sys.stderr)

    # Run migrations here, e.g.:
    #   subprocess.run(["alembic", "upgrade", "head"], check=True,
    #                  env={**os.environ, "DATABASE_URL": uri})
    # then delete_branch(project_id, info["branch_id"]) in a finally block.
    print(uri)
    return 0


if __name__ == "__main__":
    sys.exit(main())
