The fastest fix is to stop computing these two things yourself. Keep the Express app, and hand tax to a tax API and stock to a system of record that your app calls.

## Sales tax: use a tax API

Stripe's standalone Tax API fits an existing Express checkout best. You send line items and the customer's address to `stripe.tax.calculations.create`. It returns the tax per line and a total. Then you attach the calculation to the PaymentIntent and charge `amount_total`. Stripe records the transaction for reporting, which helps at filing time.

A few caveats from the docs:
- Stripe only calculates tax in jurisdictions where you've registered to collect it. Registration is still your job, and it's often where the real mistakes come from.
- Each calculation call costs money. Calculate when the address or cart changes, not on every keystroke.
- Don't use IP geolocation for the tax address beyond a rough estimate.
- Stripe Tax calculates and records tax. It doesn't file returns for you unless you add a filing partner.

If you don't use Stripe for payments, TaxJar, Avalara and Zip Tax offer similar APIs. I didn't research those, so compare them yourself.

## Two-warehouse inventory: pick one source of truth

I couldn't confirm specifics for Medusa, Square, Zoho or Shopify, so check their docs before you commit. The search results only covered the general pattern, and Shopware's multi-inventory API was the only concrete example.

- **Keep your Express site and add a stock table.** This is the least change. Add `stock(sku, warehouse_id, on_hand, reserved)` in your database.
  - At checkout, reserve stock inside a transaction. In Postgres, use `UPDATE ... SET reserved = reserved + $qty WHERE on_hand - reserved >= $qty`, and treat zero rows updated as out of stock.
  - Decrement `on_hand` when an order ships.
  - Pick the fulfilling warehouse by rule, such as nearest to the customer or the one with stock.
  - This is usually a day or two of work and fixes most overselling.
- **Adopt an inventory system and call its API.** If warehouse staff need receiving, transfers and counts, buy that instead of building it. Zoho Inventory and similar tools have APIs. Your site reads availability from them and posts orders to them.
- **Migrate to a commerce backend later.** Medusa and Shopify-style platforms have multi-location inventory built in. That's closer to a rewrite, so I'd only do it if the other two options start to strain.

## Suggested order

1. Add Stripe Tax first. It's the smallest change and removes the tax errors.
2. Add the reservation-based stock table, or integrate an inventory tool if the warehouses need real workflows.
3. Add tests for oversell races and for a few known tax cases, such as your own state, an out-of-state order and a tax-exempt order.

If you tell me your payment processor, database and the states you sell into, I can sketch the Express code for the tax call and the stock reservation.

Sources:
- [Stripe Standalone Tax APIs](https://docs.stripe.com/tax/custom)
- [Stripe Tax Calculations API](https://docs.stripe.com/api/tax/calculations/create?lang=node)
- [Stripe Tax with PaymentIntents](https://docs.stripe.com/tax/payment-intent)
- [Stripe Tax FAQ](https://docs.stripe.com/tax/faq)
- [Shopware multi-inventory API](https://developer.shopware.com/docs/guides/plugins/plugins/api/multi-inventory)
- [BigCommerce: multi-warehouse management](https://www.bigcommerce.com/glossary/multi-warehouse-management/)
- [Zoho: what is headless commerce](https://www.zoho.com/inventory/academy/order-fulfillment/what-is-headless-commerce.html)