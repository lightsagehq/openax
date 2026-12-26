I wrote `/workspace/stripe-last-month.js`. I haven't run it, because it needs your Stripe key.

```bash
STRIPE_SECRET_KEY=sk_live_... node stripe-last-month.js
```

- **Requirements:** It needs Node 18 or later and has no dependencies. A restricted key with read access to "Balance transactions" is enough.
- **Date range:** It covers the previous calendar month in UTC. Today is Dec 22, so that's November 2026.
- **Source:** It reads your Stripe balance transactions, following pagination.
- **Output:** For each currency, it prints gross payments, refunds, fees and net, plus the payment count.
- **Zero-decimal currencies:** Currencies like JPY are handled correctly.

I read "got paid" as money received from customers, not payouts to your bank. If you meant payouts, change it to list `/v1/payouts` instead. If you want a different time zone for the month boundaries, that's a small change too.