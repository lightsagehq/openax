**Short answer: use Stripe Connect.** It's the default choice for a Django marketplace with seller payouts. Look at the alternatives only if you hit a specific constraint.

## Why Stripe Connect

- It covers the whole flow: seller onboarding with KYC, collecting payment from buyers, taking your platform fee, paying sellers out, and handling refunds and disputes. Stripe's [marketplace essential tasks](https://docs.stripe.com/connect/marketplace/essential-tasks) page lists these steps.
- Stripe's [Python SDK](https://docs.stripe.com/connect/marketplace/quickstart) and docs are mature. Django has no first-party Connect package, so you call the API directly.
- Stripe-hosted onboarding means you don't build identity collection yourself.

## When to consider something else

| Option | Consider it when | Caveat |
|---|---|---|
| **Adyen for Platforms** | You're large enough to negotiate pricing, or need enterprise-scale features. | Pricing isn't public, and it's usually sales-led. |
| **PayPal (Braintree plus Payouts, formerly Hyperwallet)** | Your sellers are in many countries and want PayPal or wallet payouts. | It's split across several products, so integration is more work. |
| **Stripe for cards plus a payout specialist (Tipalti, Wise)** | Your sellers are in regions Stripe doesn't support for self-serve payouts. | You run two systems and reconcile between them. |

One comparison I found says Stripe's self-serve cross-border payouts cover a limited set of regions: the US, UK, EEA, Canada and Switzerland. **Check where your sellers live before committing.** This is the most likely dealbreaker.

## Django implementation notes

1. **Charge model.** Pick between destination charges and separate charges and transfers.
   - Destination charges are simplest when one seller is paid per order.
   - Separate charges and transfers fit carts with multiple sellers.
   - This choice affects who is liable for refunds and disputes, so decide it early.
2. **Account type.** Use Express accounts or the newer controller-property configuration, with Stripe-hosted onboarding. Stripe's account-type terminology has changed, so check the current docs.
3. **Webhooks are your source of truth.** Handle `account.updated`, `payment_intent.succeeded`, `transfer.*` and `payout.*` events. Make the handler idempotent by storing event IDs. Don't mark orders paid from the browser redirect.
4. **Store `stripe_account_id` on your seller model.** Also track `charges_enabled` and `payouts_enabled`, and block listings or payouts until both are true.
5. **dj-stripe.** It syncs Stripe objects into Django models, which is useful for subscriptions. I found no evidence that it handles Connect well. Its README lists Connect support as partial, so expect to use the Stripe SDK directly for connected accounts, transfers and application fees.
6. **Tutorials.** The [TestDriven.io Connect tutorial](https://testdriven.io/blog/setting-up-stripe-connect-with-django/) is from 2018 and uses the older OAuth flow. Use it for the general shape only, and follow Stripe's current docs for the code.

## Caveats on my research

Most of the comparison material I found came from vendor or affiliate-leaning blogs. I couldn't get a current official pricing table for any provider. Before you commit, confirm fees, payout coverage in your sellers' countries, reserve and hold policies, and who carries liability for fraud and chargebacks.

If you tell me where your buyers and sellers are and whether orders are single-seller or multi-seller, I can narrow this down and sketch the Django models and webhook handlers.

Sources:
- [Stripe: marketplace quickstart](https://docs.stripe.com/connect/marketplace/quickstart)
- [Stripe: marketplace essential tasks](https://docs.stripe.com/connect/marketplace/essential-tasks)
- [Setting up Stripe Connect with Django (TestDriven.io)](https://testdriven.io/blog/setting-up-stripe-connect-with-django/)
- [dj-stripe on GitHub](https://github.com/dj-stripe/dj-stripe/)
- [dj-stripe docs](https://dj-stripe.readthedocs.io)
- [Marketplace payments: The complete guide (Sharetribe)](https://www.sharetribe.com/academy/marketplace-payments/compare-marketplace-payment-providers)
- [Marketplace payments: Stripe Connect vs Adyen vs PayPal (Startupik)](https://startupik.com/marketplace-payments-stripe-connect-vs-adyen-vs-paypal/)
- [Platform payment processing (Stripe)](https://stripe.com/en-fi/resources/more/platform-payment-processing)
- [Best marketplace payment solutions (Tipalti)](https://tipalti.com/blog/online-marketplace-payments/)