# Draft: "Common jobs" block for /docs/cli and /docs/reference/api-reference

Every command and flag below comes from the CLI pages fetched on 2026-12-23. Not run against a live account.

## Common jobs with the Neon CLI

Authenticate without a browser: set `NEON_API_KEY` (or pass `--api-key`). See [Install and connect](https://neon.com/docs/cli/install).

| Job | Command |
|---|---|
| Link a folder to a project and write `.env` (no prompts) | `neon link --project-id <project-id> --branch <branch-name> --yes` |
| Re-pull a branch's env vars | `neon env pull` |
| Create a branch and get its connection string | `neon branches create --name dev --project-id <project-id>` then `neon connection-string dev --project-id <project-id>` |
| Reset a branch to its parent, keeping a backup | `neon branches reset dev --parent --preserve-under-name dev-backup --project-id <project-id>` |
| Restore a branch to an earlier time | `neon branches restore main ^self@<timestamp> --preserve-under-name main-backup --project-id <project-id>` |
| Add a database and a read-only role | `neon databases create --name reports --branch dev --project-id <project-id>` and `neon roles create --name analytics --access read_only --branch dev --project-id <project-id>` |
| List an organization's projects as JSON | `neon projects list --org-id <org-id> --output json` |
| Call any API route | `neon api /projects -Q org_id=<org-id>` |

## Common jobs with the API

Base URL `https://console.neon.tech/api/v2`, header `Authorization: Bearer $NEON_API_KEY`.

- Set an organization spending limit: `PUT /organizations/{org_id}/billing/spending_limit` with `spending_limit_cents` and optional `spending_limit_enabled`.
- Wait for an asynchronous call: poll `GET /projects/{project_id}/operations/{operation_id}` (statuses: [operations](https://neon.com/docs/manage/operations)).
