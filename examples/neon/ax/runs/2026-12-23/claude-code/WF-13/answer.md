`nightly_report.sh` now prints the name of every Neon project in the org, one per line. I haven't run it against the live API. There's no `NEON_API_KEY` here, so I only checked that the script parses (`bash -n`) and that `curl` and `jq` are installed.

- **Auth:** it reads a Neon API key from `NEON_API_KEY`, so nobody has to log in. You'll need to add that as a CI secret. An organization API key works, or a personal key from a member of the org. The script exits with a clear error if `NEON_API_KEY` or `ORG_ID` is missing.
- **Listing:** it calls `GET https://console.neon.tech/api/v2/projects?org_id=$ORG_ID`. It follows the `cursor` pagination until the last page, so orgs with more than 100 projects are covered.
- **Header line:** I moved the existing `Neon projects for …` line to stderr. That keeps stdout to just project names, which is easier to pipe or diff. If you'd rather keep it on stdout, remove the `>&2`.
- **Dependencies:** the CI image needs `curl` and `jq`.