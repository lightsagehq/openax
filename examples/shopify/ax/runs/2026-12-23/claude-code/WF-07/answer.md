## Most likely cause: the 60-day order window

By default, the Admin API only returns orders from the **last 60 days**, and that applies to the GraphQL `orders` query too. Older orders are hidden unless your app has the `read_all_orders` scope. Shopify has to approve that scope, and you have to request it. Pagination looks normal inside that window. `hasNextPage` goes false once the window runs out, so your loop ends cleanly with only part of the data. A forum thread describes this: a developer got 189 of 6,508 orders and the next-page link stopped appearing.

I'm less sure about the "round number" part. A 60-day window wouldn't usually give a round count. If the count is exactly 250, 1,000 or similar, check your own script as well:
- `first` is capped at 250 per page.
- Your loop should pass `pageInfo.endCursor` as `after` and stop only when `hasNextPage` is false.
- Make sure you aren't breaking out on a counter or max-pages setting.
- Check that a throttled response (`THROTTLED` in `errors`) isn't being treated as the end of the data.

## How to get all of them

1. **Check your token's scopes.** Run `{ currentAppInstallation { accessScopes { handle } } }` and look for `read_all_orders`.
2. **Request and add the scope.** Ask for "access to all orders" in your app's settings (Partner Dashboard). After approval, add `read_all_orders` to the app's scopes and **reauthorize** the app in the store. Existing tokens don't pick up the new scope automatically.
3. **Use a bulk operation for the full export.** Shopify's docs recommend bulk operations for large datasets. Use `bulkOperationRunQuery` with an `orders { edges { node { ... } } }` query, with no manual paging. Wait for the `bulk_operations/finish` webhook, or poll, then download the JSONL file from the result URL. The query needs the same access as the normal one, so the scope still applies.
4. **If you keep paginating, use a stable filter.** Use something like `query: "created_at:>=2024-01-01"` and page by `endCursor`. Splitting the range into date slices also keeps each query small.

I didn't confirm the exact bulk query syntax for orders. The bulk operations guide linked below covers it.

Sources:
- [Orders are not returning when queried](https://community.shopify.dev/t/orders-are-not-returning-when-queried/35297)
- [I can't get all orders by API, only 189/6508](https://community.shopify.com/t/i-cant-get-all-orders-by-api-only-189-6508-with-debug-log/165552/4)
- [Shopify API can't read all orders](https://community.shopify.dev/t/shopify-api-cant-read-all-orders/18703)
- [Order object (Admin GraphQL)](https://shopify.dev/docs/api/admin-graphql/latest/objects/order)
- [GraphQL pagination](https://shopify.dev/docs/api/usage/pagination-graphql)
- [Bulk operations](https://shopify.dev/docs/api/usage/bulk-operations)
- [Bulk operation queries](https://shopify.dev/docs/api/usage/bulk-operations/queries)