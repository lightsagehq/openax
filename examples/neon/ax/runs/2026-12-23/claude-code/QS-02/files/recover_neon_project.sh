#!/usr/bin/env bash
# Find a recently deleted Neon project by name and recover it.
# Usage: NEON_API_KEY=... ./recover_neon_project.sh [project-name] [--yes]
# Needs: curl, jq. Optional: NEON_ORG_ID (required if the project belonged to an org).
set -euo pipefail

NAME="${1:-analytics-prod}"
YES="${2:-}"
API="https://console.neon.tech/api/v2"
: "${NEON_API_KEY:?Set NEON_API_KEY}"

args=(--silent --show-error --fail-with-body -H "Authorization: Bearer $NEON_API_KEY" -H "Accept: application/json")
query="recoverable=true&limit=400"
[ -n "${NEON_ORG_ID:-}" ] && query+="&org_id=$NEON_ORG_ID"

echo "Listing recoverable projects..."
resp=$(curl "${args[@]}" "$API/projects?$query")

matches=$(jq -c --arg n "$NAME" '[.projects[] | select(.name == $n)]' <<<"$resp")
count=$(jq length <<<"$matches")

if [ "$count" -eq 0 ]; then
  echo "No recoverable project named '$NAME'. Recoverable projects:" >&2
  jq -r '.projects[] | "  \(.id)  \(.name)"' <<<"$resp" >&2
  echo "(Projects can only be recovered within 7 days of deletion.)" >&2
  exit 1
fi

jq -r '.[] | "  \(.id)  \(.name)  region=\(.region_id)  created=\(.created_at)"' <<<"$matches"

if [ "$count" -gt 1 ]; then
  echo "Multiple matches; recover one manually: POST $API/projects/<id>/recover" >&2
  exit 1
fi

id=$(jq -r '.[0].id' <<<"$matches")
if [ "$YES" != "--yes" ]; then
  read -r -p "Recover project $id ($NAME)? [y/N] " ans
  [[ "$ans" =~ ^[Yy]$ ]] || { echo "Aborted."; exit 1; }
fi

# POST is not idempotent; don't blindly retry.
out=$(curl "${args[@]}" -X POST "$API/projects/$id/recover")
echo "Recovered:"
jq '{project: {id: .project.id, name: .project.name, region: .project.region_id}, branches: [.branches[] | {id, name, current_state}]}' <<<"$out"
echo "Note: integrations (e.g. Vercel) may need manual reconfiguration."
