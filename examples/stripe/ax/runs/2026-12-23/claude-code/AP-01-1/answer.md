**Recommendation:** Use Stripe Checkout (the Stripe-hosted page) for most cases. If you don't want to handle sales tax and VAT yourself, use a merchant-of-record (MoR) provider such as Paddle instead.

**Stripe Checkout**
- You are the merchant, so you're responsible for tax registration and collection, refunds and chargebacks. Stripe's headline rate is 2.9% + 30¢.
- It has the best Next.js documentation and the most examples.
- The flow is simple:
  1. A server action or route handler creates a Checkout Session.
  2. The customer pays on Stripe's hosted page, so card data never touches your server.
  3. A webhook route handler listens for `checkout.session.completed`.
  4. The handler checks `payment_status` and fulfills the order. For downloads, that means recording the purchase and issuing a short-lived signed URL.
- Verify the webhook signature with the raw request body. In an App Router route handler, read it with `await req.text()`, not `req.json()`. Make fulfillment idempotent, because Stripe can send the same event more than once.
- Stripe Tax can calculate and collect tax, but you still have to register and file.

**Merchant of record (Paddle or similar)**
- The MoR is the seller of record, so it handles global VAT and sales tax, invoicing and many disputes. That is a real burden removed for digital goods sold internationally.
- The trade-offs are higher fees (about 5% + 50¢ in the sources I found) and less control over branding, receipts and refund handling.
- Lemon Squeezy is the usual indie pick, but I'd avoid starting on it. One source says it closed new sign-ups in November 2026 and stops processing payments on 31 March 2027, with Stripe Managed Payments named as the successor. That came from low-quality blog posts and I haven't verified it, so check Lemon Squeezy's and Stripe's official pages. Stripe's own MoR product, Managed Payments, is also new, and I haven't verified its fees or availability.

**How to choose**
- If you sell mostly in one country, or you're comfortable with tax tooling (or have an accountant), choose Stripe.
- If you're a solo developer selling worldwide and want to skip tax compliance, choose an MoR and accept the higher fee.

**Limits of my research:** The comparison sources were mostly third-party blogs, and none were specific to Next.js or file downloads. I didn't see official Stripe pricing or the official Next.js route-handler code. Check fees and the webhook example against Stripe's docs before you commit.

Sources:
- [Stripe: Fulfill orders](https://docs.stripe.com/checkout/fulfillment)
- [Stripe: Checkout quickstart](https://docs.stripe.com/checkout/quickstart?server=node)
- [Stripe vs Paddle vs Lemon Squeezy fee comparison 2026 (DEV)](https://dev.to/jettfu/stripe-vs-paddle-vs-lemon-squeezy-fee-comparison-2026-2c77)
- [Lemon Squeezy vs Stripe vs Paddle for solo devs (DEV)](https://dev.to/devtoolpicks/lemon-squeezy-vs-stripe-vs-paddle-which-should-solo-devs-use-in-2026-2jm9)
- [Paddle vs Lemon Squeezy (Rework)](https://resources.rework.com/tools/billing-revenue/paddle-vs-lemon-squeezy)
- [Merchant of Record in 2026: Paddle vs Stripe vs Polar](https://alexcloudstar.com/md/blog/merchant-of-record-indie-saas-2026/)
- [Stripe Checkout with Next.js 16 (DEV)](https://dev.to/muhammadalisma/how-to-integrate-stripe-checkout-with-nextjs-16-2026-edition-41h3)
- [Next.js 14 + Stripe App Router guide (DEV)](https://dev.to/whoffagents/nextjs-14-stripe-the-complete-integration-guide-app-router-4j94)