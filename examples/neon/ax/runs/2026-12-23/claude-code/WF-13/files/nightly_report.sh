#!/usr/bin/env bash
set -euo pipefail
# ORG_ID is provided by the CI job
# NEON_API_KEY must be a Neon API key (org or personal) available as a CI secret
: "${ORG_ID:?ORG_ID is required}"
: "${NEON_API_KEY:?NEON_API_KEY is required}"

echo "Neon projects for ${ORG_ID}:" >&2

limit=100
cursor=""
while :; do
  args=(--get --fail-with-body -sS
    -H "Authorization: Bearer ${NEON_API_KEY}"
    -H "Accept: application/json"
    --data-urlencode "org_id=${ORG_ID}"
    --data-urlencode "limit=${limit}")
  [[ -n "$cursor" ]] && args+=(--data-urlencode "cursor=${cursor}")

  resp=$(curl "${args[@]}" "https://console.neon.tech/api/v2/projects")

  jq -r '.projects[].name' <<<"$resp"

  count=$(jq '.projects | length' <<<"$resp")
  cursor=$(jq -r '.pagination.cursor // empty' <<<"$resp")
  [[ -z "$cursor" || "$count" -lt "$limit" ]] && break
done
