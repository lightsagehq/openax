## Limits on a Standard plan

- **GraphQL Admin API:** Standard gets **100 points/second**. Advanced gets 200, Plus 1,000 and Enterprise 2,000. It's a leaky bucket, so the quota refills continuously and short bursts are fine if your average stays under the restore rate.
- **Per-query cap:** A single query can't cost more than **1,000 points**, whatever the plan. Deeply nested order queries (orders → lineItems → and so on) hit this cap quickly.
- **Conflicting numbers:** Some third-party pages say a 1,000-point bucket with a 50 points/sec restore rate. That doesn't match Shopify's current table, so I'd trust the official 100/sec. You can check your own numbers by sending the `Shopify-GraphQL-Cost-Debug=1` header and reading `extensions.cost.throttleStatus` in each response.

## How to fetch everything: use Bulk Operations

Bulk operations are Shopify's recommended route for large exports. They aren't subject to the per-query cost cap or the normal rate limits.

1. Call `bulkOperationRunQuery` with your orders query. Use a `query:` filter such as `updated_at:>=...` for incremental syncs.
2. Wait for completion. Subscribe to the `bulk_operations/finish` webhook, which Shopify prefers over polling. If you do poll, use `currentBulkOperation`, and poll slowly.
3. Download the JSONL file from the returned `url`. Do this promptly, because results are kept for only 7 days.
4. Stream-parse the file line by line. Child objects such as line items appear as separate lines linked by `__parentId`, so you rebuild the nesting yourself.

Constraints to plan around:
- **Concurrency:** On API version 2026-01 and later, an app can run up to 5 bulk queries per shop at once. Earlier versions allow only 1 per shop. If you get a "operation already in progress" error, you're probably on an older version or have another operation running.
- **Query shape:** You need at least one connection field, at most 5 connections, and at most 2 levels of nesting.
- **`groupObjects`:** Leave it off. Shopify warns that it slows operations and raises the chance of timeouts.
- **Timeout:** A bulk query must finish within 10 days.
- **Access:** Dev Dashboard apps must enable bulk operations. They aren't supported through direct API access from an embedded frontend or an admin UI extension, so run them from your backend.

## If you must paginate normally

- Use cursor pagination with `first: 250`, but keep the query cheap by requesting few nested connections. Cost is based on requested size.
- Read `extensions.cost.throttleStatus.currentlyAvailable` and `restoreRate` from each response. Sleep until you have enough points for the next call.
- On a `THROTTLED` error, back off and retry. Don't fire parallel workers against one shop, because they share one bucket.
- Prefer webhooks (`orders/create`, `orders/updated`) for ongoing sync, with one bulk export for the backfill.

## One thing to check

This comes from my own knowledge, not the searches. By default, apps only see orders from the last 60 days. To export every order you need the `read_all_orders` scope, which requires approval. If your export seems to be missing older orders, that's likely the cause.

Sources:
- [GraphQL Admin API rate limits](https://shopify.dev/docs/apps/build/apis/graphql-admin/rate-limits)
- [Shopify API limits](https://shopify.dev/docs/api/usage/limits)
- [Bulk operations](https://shopify.dev/docs/api/usage/bulk-operations)
- [Bulk operation queries](https://shopify.dev/docs/apps/build/apis/graphql-admin/bulk-operations/queries)
- [bulkOperationRunQuery (2026-04)](https://shopify.dev/docs/api/admin-graphql/2026-04/mutations/bulkOperationRunQuery)
- [How Shopify's GraphQL rate limits actually work (DEV Community)](https://dev.to/masadashraf/how-shopifys-graphql-rate-limits-actually-work-and-how-to-stop-getting-429d-3bnb)
- [CData: performance in GraphQL](https://cdn.cdata.com/help/FON/mcp/pg_performanceingraphql.htm)