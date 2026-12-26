# Draft: put the numbers agents miss at the top of the page

Three docs evals failed because the answer left out a figure that is on the page, lower down. In each run the agent searched, did not open the page, and answered from snippets and memory (ax/runs/2026-12-23/investigations/).

## https://shopify.dev/docs/apps/build/apis/graphql-admin/rate-limits (WF-06)

Add to the first paragraph:

> On the Standard plan an app gets a 2,000-point bucket that refills at 100 points per second. Advanced: 4,000 and 200. Shopify Plus: 20,000 and 1,000. Shopify for enterprise: 40,000 and 2,000.

## https://shopify.dev/docs/api/usage/pagination-graphql (WF-07)

Add to the intro (it now says only the 250 maximum):

> A page returns at most 250 objects, and pagination stops at 25,000 objects in total. Counts above 25,000 return 25,001. To read more than that, add filters or use a bulk query operation.

## https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens (QS-06)

Add after the first paragraph, and repeat in the Dec 1, 2026 changelog post:

> Expiring offline access tokens last 1 hour and come with a refresh token that lasts 90 days. Non-expiring offline tokens stay valid until the app is uninstalled or its client secret is revoked. Apps created on or after December 1, 2026 must use expiring tokens.
