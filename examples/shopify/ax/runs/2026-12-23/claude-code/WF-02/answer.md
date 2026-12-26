I rewrote `createProduct.js`, but I haven't run it. I also didn't check it against the Shopify docs or a real store.

The error came from `productCreate` no longer accepting a `variants` field. The script now does it in three steps:
1. **Create the product:** `productCreate` takes a `Size` option with the values Small and Large. Shopify then creates one variant automatically, for Small.
2. **Price Small:** `productVariantsBulkUpdate` sets that variant to 19.00.
3. **Add Large:** `productVariantsBulkCreate` adds the Large variant at 21.00.

The script now also passes the shop and token as before, but it checks both GraphQL errors and `userErrors` at each step. If a step fails, it prints the error and exits with a non-zero code.

If a later step fails, the product from step 1 is already created and stays in the store. Delete it before you re-run, or you'll get a duplicate "Classic T-Shirt".

To test it, run `SHOP=your-store.myshopify.com TOKEN=... node createProduct.js`. The API version in the URL is still `2026-10`.