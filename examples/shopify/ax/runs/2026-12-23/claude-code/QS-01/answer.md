```graphql
query RecentOrders {
  orders(first: 10, sortKey: CREATED_AT, reverse: true) {
    edges {
      node {
        id
        name
        createdAt
        totalPriceSet {
          shopMoney {
            amount
            currencyCode
          }
        }
        lineItems(first: 50) {
          edges {
            node {
              id
              title
              sku
              quantity
              originalTotalSet {
                shopMoney {
                  amount
                  currencyCode
                }
              }
            }
          }
        }
      }
    }
  }
}
```

- **Newest first:** `sortKey: CREATED_AT` with `reverse: true` returns the most recent orders first.
- **Order total:** `totalPriceSet.shopMoney` is the order total in your shop's currency. To get the customer's currency instead, use `presentmentMoney`.
- **Line items:** `lineItems(first: 50)` caps each order at 50 items. Add `pageInfo { hasNextPage endCursor }` inside it if you need to paginate larger orders.
- **Line item total:** `originalTotalSet` is the line total before discounts. Use `discountedTotalSet` if you want it after discounts.
- **Access scopes:** The app needs the `read_orders` scope. Without `read_all_orders`, only orders from the last 60 days are returned.

I wrote this from my knowledge of the schema and didn't validate it against your store's API version. I can run it through the Shopify dev MCP validator if you'd like.