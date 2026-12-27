I added Stripe Checkout (Stripe's hosted payment page) to `/workspace`. It's untested end to end because I have no Stripe keys here. `node --check server.js` passes, but I haven't run the server or made a payment.

**How it works**
- `public/index.html` has a "Buy now" button that POSTs to `/create-checkout-session`.
- `server.js` creates a Checkout Session in `payment` mode and redirects to it with a 303. The $29 price (`unit_amount: 2900`, USD) is set on the server, so the client can't change it.
- Stripe takes the payment, then sends the buyer to `success.html`.
- Stripe also calls `/webhook`, which verifies the signature and fulfills the order on `checkout.session.completed` and `checkout.session.async_payment_succeeded`.
- Fulfillment re-fetches the session and skips it if `payment_status` is `unpaid`. It records the order in `orders.json`, keyed by session ID, so duplicate webhook deliveries are harmless.
- Fulfillment runs from the webhook, not the success page. Stripe's fulfillment guide says redirects can be missed and webhooks are the reliable path.
- The webhook route is registered before any JSON body parsing. Signature verification needs the raw body, so don't add `express.json()` above it.

**To run it**
1. Copy `.env.example` to `.env` and set `STRIPE_SECRET_KEY` to your test-mode key (`sk_test_...`).
2. In a second terminal, run `stripe listen --forward-to localhost:4242/webhook`. It prints a `whsec_...` secret. Put that in `.env` as `STRIPE_WEBHOOK_SECRET`.
3. Run `npm start`, open http://localhost:4242, and pay with the test card `4242 4242 4242 4242` (any future expiry and any CVC).

**Still to do**
- The `TODO` in `fulfill()` is where you grant course access or email the buyer. Right now it only logs and records the order.
- `orders.json` is a placeholder. Use your real database, with a unique constraint on the session ID.
- For production, set `BASE_URL` to your real domain. Create a webhook endpoint in the Stripe Dashboard, since `stripe listen` is for local use only. Switch to live keys.
- `/create-checkout-session` is open to anyone, so add rate limiting if you expect abuse.
- Optional: to tie a purchase to a logged-in user, pass `client_reference_id` or `customer_email` when creating the session.

The search results didn't include a complete Express server, so I put the code together from the separate doc pages. Check `server.js` against the current docs before shipping.

Sources:
- [Stripe: Fulfill orders](https://docs.stripe.com/checkout/fulfillment.md)
- [Stripe: Build a Stripe-hosted checkout page (Node quickstart)](https://docs.stripe.com/checkout/quickstart?server=node)
- [Stripe: Accept a payment (Node)](https://docs.stripe.com/payments/accept-a-payment?lang=node)
- [Stripe: Fulfill orders (custom checkout, webhook and CLI testing)](https://docs.stripe.com/checkout/custom-checkout/fulfill-orders)