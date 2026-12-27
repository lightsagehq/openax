# Draft: tell agents `payment_method_types` is gone from SDK v23 (Node) and v16 (Python)

Where: the Checkout Session, PaymentIntent and SetupIntent create reference pages (`https://docs.stripe.com/api/checkout/sessions/create`, `https://docs.stripe.com/api/payment_intents/create`), the Checkout quickstart (`https://docs.stripe.com/checkout/quickstart`), and the dynamic payment methods guide (`https://docs.stripe.com/payments/payment-methods/dynamic-payment-methods`).

Evidence: 3 of 3 SDK runs on these jobs (QS-03, WF-02, WF-03) passed `payment_method_types` after installing stripe-node 23.4.0 or stripe-python 17.2.0, where the stripe-node and stripe-python changelogs list it as removed (23.0.0 and 16.0.0, 2026-09-30). None opened a docs page first.

## Add near the top of each create reference page

> **Removed in API version 2026-09-30.endive (stripe-node 23, stripe-python 16).** `payment_method_types` no longer exists on this request. Remove it to use dynamic payment methods, or pass `allowed_payment_method_types` to limit what is offered. See [Migrate to dynamic payment methods](https://docs.stripe.com/payments/payment-methods/dynamic-payment-methods).

## Add a before/after block to the migration guide

```js
// Before (stripe-node 22 and earlier)
await stripe.checkout.sessions.create({ mode: 'payment', payment_method_types: ['card'], /* ... */ });

// After (stripe-node 23)
await stripe.checkout.sessions.create({ mode: 'payment', allowed_payment_method_types: ['card', 'link'], /* ... */ });
```

```python
# Before (stripe-python 15 and earlier)
client.v1.payment_intents.create(params={"amount": 4800, "currency": "usd", "payment_method_types": ["card"]})

# After (stripe-python 16 and later)
client.v1.payment_intents.create(params={"amount": 4800, "currency": "usd", "automatic_payment_methods": {"enabled": True}})
```

(Check both snippets against the reference pages before publishing; they come from the changelog entries, not from a run.)

## Also

- Print a one-line notice from the SDK when a removed parameter is sent. stripe-node 23.0.0 already shows "Stripe notices" to AI agents, so the channel exists.
- Add the change to the AGENTS.md draft in `agents-md.md`.
