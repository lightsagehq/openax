# Redirects for paths agents guess

Each of these returned 404 for every agent profile in `ax/site-check.json`. Add them in the docs host's redirect config.

| From | To |
|---|---|
| `/getting-started` | `/introduction` |
| `/installation` | `/sdks/overview` |
| `/reference` | `/api-reference/v2-introduction` |
| `/openapi.json` | `/api-reference/v2-openapi.json` |
| `/openapi.yaml` | `/api-reference/v2-openapi.json` |

Targets checked: https://docs.firecrawl.dev/introduction, https://docs.firecrawl.dev/sdks/overview, https://docs.firecrawl.dev/api-reference/v2-introduction, https://docs.firecrawl.dev/api-reference/v2-openapi.json. (`/openapi.yaml` points to the JSON file because no YAML copy is published; publish one if you want it served as YAML.)
