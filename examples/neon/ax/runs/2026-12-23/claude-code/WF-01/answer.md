I wrote `/workspace/neon_test_branch.py`. I haven't run it, because that needs your Neon credentials.

`create_ready_branch()` creates the branch with a read-write compute endpoint and returns only once all of these are true:
1. Every operation the create call started has the status `finished`. If one fails, is cancelled or is skipped, the script raises an error.
2. The branch's `current_state` is `ready`.
3. The compute endpoint has left `init` and is `idle` or `active`.

It polls every 2 seconds and times out after 300 seconds. If anything fails or times out, it deletes the half-created branch so nothing is left behind. Once the branch is ready, it fetches the connection URI, prints it to stdout and logs progress to stderr.

**Usage**
```
export NEON_API_KEY=... NEON_PROJECT_ID=...   # optional: NEON_PARENT_ID, NEON_DATABASE, NEON_ROLE
python neon_test_branch.py
```

- **Migrations:** `main()` has a comment showing where to run them, for example with `subprocess.run(["alembic", "upgrade", "head"], env=...)` and `DATABASE_URL` set to the URI.
- **Cleanup:** the script doesn't delete the branch after your test run. Call `delete_branch()` in a `finally` block once the run is done.
- **Defaults:** the database and role default to `neondb` and `neondb_owner`. Override them with `NEON_DATABASE` and `NEON_ROLE` if yours differ.
- **Dependency:** it needs `requests`.