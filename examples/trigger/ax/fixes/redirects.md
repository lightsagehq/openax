# Draft: redirects for paths agents guess

From the site check (`ax/site-check.json`, `guessed_paths`). These paths return 404 for agents.

| Path | Suggested target | Note |
|---|---|---|
| /docs/quickstart | https://trigger.dev/docs/quick-start | |
| /docs/getting-started | https://trigger.dev/docs/quick-start | |
| /docs/installation | https://trigger.dev/docs/manual-setup | install steps for the SDK are on the manual setup page |
| /docs/authentication | https://trigger.dev/docs/management/authentication | |
| /docs/errors | https://trigger.dev/docs/troubleshooting | |
| /docs/api-reference | https://trigger.dev/docs/management/overview | the check suggested /docs/ai-chat/reference, which is the AI agents SDK reference, not the REST API |
| /docs/reference | https://trigger.dev/docs/management/overview | same |
| /docs/sdks | https://trigger.dev/docs/quick-start | |
| /openapi.json, /openapi.yaml | https://trigger.dev/docs/v3-openapi.yaml | the spec is served there (HTTP 200) |

Also consider a `/vs/hatchet` page: it returns 404 today while /vs/inngest, /vs/temporal and /vs/bullmq exist.
