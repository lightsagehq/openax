I wrote `/workspace/recover_neon_project.sh`. It passes a syntax check, but I haven't run it against Neon because I don't have your API key.

**Usage**
```bash
export NEON_API_KEY=...        # needs access to the project's account
# export NEON_ORG_ID=org-...   # if the project belonged to an organization
./recover_neon_project.sh analytics-prod        # asks before recovering
./recover_neon_project.sh analytics-prod --yes  # skips the prompt
```

**What it does**
1. It lists deleted projects with `GET /projects?recoverable=true`.
2. It filters the list for an exact name match. If nothing matches, it prints what is recoverable. If several projects match, it prints them and stops, so it never picks one for you.
3. It asks you to confirm, then calls `POST /projects/{id}/recover`. It prints the recovered project and its branches.

**Limits**
- Recovery only works within 7 days of deletion. Neon's docs say branches, endpoints, settings and connection strings come back, and that there's no recovery fee during that window.
- Integrations such as Vercel may need to be reconfigured afterward.
- The script doesn't retry the POST, because the docs say retrying isn't safe.
- The docs don't describe the response fields for the list call. The script assumes a `.projects[]` array with `id`, `name`, `region_id` and `created_at`, so check that first if the list step fails.

Sources:
- [Neon: recover project](https://neon.com/docs/reference/api/projects/recover-project)
- [Neon: delete project](https://neon.com/docs/reference/api/projects/delete-project)