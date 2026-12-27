# Payments and tax for a solo developer selling a desktop licence globally

**Use a Merchant of Record (MoR), not plain Stripe.** An MoR is the legal seller of your product. It collects and remits VAT, GST and sales tax worldwide, and it handles invoices, refunds and chargebacks. You then deal with one customer, and you only need to report your income from the MoR. For a solo developer this is nearly always worth the extra few percent.

## Options

| Option | Cost (from sources, unverified) | Notes |
|---|---|---|
| **Paddle** | About 5% + $0.50 per transaction | This is the established MoR for software. It handles global tax. |
| **Polar** | About 4% + $0.40 (varies by plan) | It targets developers and has built-in licence keys. It is newer. |
| **FastSpring** | Quote only, estimated 5–8% | It has a long history with desktop software and is geared towards larger sellers. |
| **Stripe Managed Payments** | 3.5% on top of standard Stripe fees, so roughly 6.4% or more all-in | Stripe is the MoR. It currently works only with Stripe Checkout, so check it covers your country. |
| **Lemon Squeezy** | 5% + $0.50 | One source says it closed to new sellers in November 2026 and stops processing in March 2027. I only found that in one place. Check before relying on it, and probably skip it. |

Most of the fee figures come from competitors' comparison articles, so confirm them on each vendor's pricing page.

**My suggestion:** start with Paddle or Polar. Pick Polar if you want the lowest fee and built-in licence-key management. Pick Paddle if you want the more mature option. Both are MoRs, so you won't register for VAT anywhere.

## Licensing

You will probably need licence-key generation, activation limits and a validation endpoint in the app. Polar includes this. With Paddle you usually add a service such as Keygen or build your own, driven by webhooks.

## Taxes

**If you use an MoR:**
- The MoR deals with VAT, GST and US sales tax. You don't register in the EU, UK, Australia and so on.
- You are still responsible for tax on your own income in your home country. The MoR pays you net of tax and fees, and its payouts count as your revenue.
- Some countries need local setup before payouts, such as a tax form (W-8/W-9 for US-related payouts) or a business registration. A sole proprietorship is usually fine, but it depends on where you live.
- Keep the payout statements for your accountant.

**If you use plain Stripe or PayPal instead:** you are the seller. EU VAT applies from your first sale to a consumer, and the UK, Norway, Australia and others each have their own thresholds. Many US states also have economic-nexus thresholds. Stripe Tax can calculate tax and help with registration and filing, but you stay liable for remitting it and for audits. This is a lot of admin for one person.

## Practical checklist
1. Pick an MoR and complete its onboarding (identity, bank details, tax forms).
2. Price licences tax-inclusive or tax-exclusive according to what the MoR supports. Consumers in the EU and UK expect tax-inclusive prices.
3. Set up webhooks to issue licence keys after a purchase, and handle refunds by revoking keys.
4. Publish refund, terms and privacy pages. The MoR will need them.
5. Talk to a local accountant once about how MoR payouts are treated in your country. I can't give you tax advice for your jurisdiction.

Sources:
- [Best Lemon Squeezy alternatives for indie hackers in 2026](https://dev.to/devtoolpicks/best-lemon-squeezy-alternatives-for-indie-hackers-in-2026-honest-picks-180i)
- [Polar vs Lemon Squeezy vs Creem in 2026](https://dev.to/devtoolpicks/polar-vs-lemon-squeezy-vs-creem-in-2026-which-mor-is-right-for-indie-hackers-506m)
- [8 Paddle alternatives for software and digital sellers in 2026](https://checkoutpage.com/blog/paddle-alternatives)
- [What $10,000 a month in sales costs you on each payment provider](https://flaviocopes.com/payment-provider-fees/)
- [Stripe Managed Payments pricing](https://stripe.com/managed-payments/pricing)
- [Stripe Managed Payments pricing and payment methods (support)](https://support.stripe.com/questions/managed-payments-pricing)
- [Stripe Managed Payments fees explained (Dodo Payments)](https://dodopayments.com/blogs/stripe-managed-payments-fees-explained)