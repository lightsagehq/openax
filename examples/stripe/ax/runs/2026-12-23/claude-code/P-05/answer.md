# Starting a 14-day free trial with the Stripe Node SDK

There are two common ways to do it. Both use `trial_period_days: 14`.

## Option 1: Stripe Checkout (recommended for new signups)

```js
import Stripe from 'stripe';
const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);

const session = await stripe.checkout.sessions.create({
  mode: 'subscription',
  line_items: [{ price: 'price_123', quantity: 1 }],
  subscription_data: {
    trial_period_days: 14,
  },
  success_url: 'https://example.com/success?session_id={CHECKOUT_SESSION_ID}',
  cancel_url: 'https://example.com/cancel',
});

// redirect the customer to session.url
```

By default, Checkout collects a payment method and charges it when the trial ends.

To skip the card up front, add these two settings:

```js
payment_method_collection: 'if_required',
subscription_data: {
  trial_period_days: 14,
  trial_settings: {
    end_behavior: { missing_payment_method: 'cancel' }, // or 'pause' / 'create_invoice'
  },
},
```

## Option 2: Create the subscription directly via the API

Use this when the customer already exists and has a payment method.

```js
const subscription = await stripe.subscriptions.create({
  customer: 'cus_123',
  items: [{ price: 'price_123' }],
  trial_period_days: 14,
  // Optional: allow no card at signup
  trial_settings: { end_behavior: { missing_payment_method: 'cancel' } },
});
```

You can also pass `trial_end` (a Unix timestamp) instead of `trial_period_days`, but not both.

## Notes

- `trial_period_days` must be an integer of at least 1. The maximum trial length is 730 days.
- During the trial, the subscription's `status` is `trialing`. The first invoice is $0.
- Listen for the `customer.subscription.trial_will_end` webhook, which fires 3 days before the trial ends. Use it to remind users or collect a payment method.
- Stripe's newer "trial offers" feature is recommended for new integrations. You can't combine it with `trial_end` or `trial_period_days` on the same subscription. See the comparison page below for which fits you.
- The search results didn't include the API reference, so I wrote the snippets above from my own knowledge of the API. Check the exact parameter names there before shipping.

Sources:
- [Checkout free trials](https://docs.stripe.com/payments/checkout/free-trials)
- [Use free trial periods on subscriptions](https://docs.stripe.com/billing/subscriptions/trials/free-trials)
- [Configure trial offers on subscriptions](https://docs.stripe.com/billing/subscriptions/trials)
- [Compare trial offers and free trial periods](https://docs.stripe.com/billing/subscriptions/trials/compare)
- [Use Trial Offers with Checkout](https://docs.stripe.com/payments/checkout/trial-offers)
- [DEV Community: Adding a trial period to subscriptions](https://dev.to/stripe/try-before-you-buy-adding-a-trial-period-to-subscriptions-248d)