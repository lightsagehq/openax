# Site check: https://shopify.dev/docs (2026-12-23)

15 pages fetched (from the sitemap, 8,570 docs pages in all) once per agent profile.

| Check | Browser | Claude Code | Codex / ChatGPT | curl | Cursor | Copilot |
|---|---|---|---|---|---|---|
| Pages readable | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Blocked | 0 | 0 | 0 | 0 | 0 | 0 |
| Empty without JavaScript | 0 | 0 | 0 | 0 | 0 | 0 |
| Markdown on `Accept: text/markdown` | 14 | 15 | 15 | 14 | 14 | 15 |

- llms.txt and llms-full.txt exist; 0 of 25 links checked were broken. robots.txt blocks no agent.
- The checker's "Markdown copies: 1 of 15" is a false alarm: the sitemap URLs already end in `.md`, so it asked for `.md.md`. A plain `<page>.md` returns Markdown.

## Problems, worst first

1. 11 guessed paths return 404: /docs/quickstart, /docs/getting-started, /docs/installation, /docs/authentication, /docs/errors, /docs/api-reference, /docs/reference, /docs/sdks, /docs/changelog, /openapi.json, /openapi.yaml. Redirects are right for four (api-reference, authentication, changelog, sdks); /openapi.* has no target because the API is GraphQL. Draft: ax/fixes/redirects.md.
2. Three changelog links return 404: /changelog/updates-to-webhook-retry-mechanism (linked from the webhook troubleshooting page), /changelog/remove-rate-limits-on-the-storefront-api and /changelog/storefront-api-checkout-throttle (cited by an agent in a run).
3. Some URLs now redirect (301): /docs/apps/build/webhooks/subscribe/https to /webhooks/verify-deliveries, and /docs/apps/build/graphql/migrate/new-product-model to /product-merchandising/products-and-collections. They resolve, so no action, but anything that links to the old paths takes a hop.
