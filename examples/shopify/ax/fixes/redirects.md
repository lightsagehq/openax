# Draft: redirects and broken links on shopify.dev

## Guessed paths that return 404 (from ax/site-check.json)

| Agents try | Redirect to | Note |
|---|---|---|
| https://shopify.dev/docs/api-reference | https://shopify.dev/docs/api | API reference index |
| https://shopify.dev/docs/authentication | https://shopify.dev/docs/apps/build/authentication-authorization | |
| https://shopify.dev/docs/changelog | https://shopify.dev/changelog | |
| https://shopify.dev/docs/sdks | https://shopify.dev/docs/api/libraries-and-templates | |
| https://shopify.dev/docs/quickstart | https://shopify.dev/docs/apps/build/scaffold-app | only if you consider scaffolding an app the quickstart |
| https://shopify.dev/docs/getting-started | (owner decision) | Shopify has several starting points (apps, themes, Hydrogen), so no single target is right |
| https://shopify.dev/docs/errors, /docs/reference, /docs/installation | (owner decision) | no obvious single page |
| https://shopify.dev/openapi.json, /openapi.yaml | none | Shopify's API is GraphQL; nothing to redirect to |

## Links on shopify.dev that 404

Cited by agents in AP-01-1 and the troubleshooting page. Re-link each to a live page, or restore the post.

| Dead URL | Where it came from | Suggested target |
|---|---|---|
| https://shopify.dev/changelog/updates-to-webhook-retry-mechanism | linked from https://shopify.dev/docs/apps/build/webhooks/troubleshooting-webhooks | https://shopify.dev/docs/apps/build/webhooks/troubleshooting-webhooks |
| https://shopify.dev/changelog/remove-rate-limits-on-the-storefront-api | cited in AP-01-1 | https://shopify.dev/docs/api/storefront |
| https://shopify.dev/changelog/storefront-api-checkout-throttle | cited in AP-01-1 | https://shopify.dev/docs/api/storefront |
