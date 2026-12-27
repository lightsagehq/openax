**Short answer:** it depends on whether you already have a storefront. There isn't one best API, but these are the usual choices.

| Situation | Pick | Why |
|---|---|---|
| You have no store yet, or you're on Shopify | **Shopify + Recharge** (or Shopify's native Subscription Contract and Billing APIs) | You get the catalog, checkout, fulfillment and subscription lifecycle already built. Both expose webhooks for subscription and billing-attempt events (success, failure, challenged). |
| You're building a custom or headless backend | **Stripe Billing** | It has a clean API, strong webhooks and good mobile SDKs, including Apple Pay. You build the catalog, shipping and order management yourself. |
| You want a headless commerce platform with subscriptions built in | **Swell** | It's API-first with native subscriptions. It's less proven than the options above, and I only saw it recommended in a Swell blog post. |
| You want a platform built for boxes | **Cratejoy** | It's designed specifically for subscription boxes, but it's less suited to a custom mobile app. |

**My recommendation for a mobile app:**
- If you want to ship quickly, use Shopify with Recharge and the Storefront API. Build the app as a headless client and take order and subscription events through webhooks.
- If you want full control and already have a backend, use Stripe Billing, plus your own order and fulfillment service. Subscribe to `invoice.paid`, `invoice.payment_failed` and `customer.subscription.updated|deleted`.
- Native Shopify subscriptions only support weekly, monthly and annual billing. If you need quarterly or custom cadences, check whether Recharge covers them.

**Payments and app store rules:**
- Physical goods and real-world services generally fall outside Apple and Google in-app purchase. You'd use Stripe, Apple Pay or card entry instead. Apple's guideline 3.1.3(e) is the one to check.
- Because subscription boxes recur, they could be treated as a gray area. I found no source that addresses boxes directly, so read the current App Review Guidelines.
- RevenueCat sits on top of the store billing systems, so it doesn't fit physical boxes. It only makes sense if you also sell digital content.

**Caveats:**
- Most of what I found was vendor marketing, and I didn't find a neutral comparison of webhook coverage or mobile SDKs.
- I also didn't check the vendors' developer docs. Check the webhook event lists and rate limits for your shortlisted options before you commit.
- One result claimed Recharge acquired Skio in April 2026. It came from a competitor and I couldn't confirm it.

If you tell me your backend stack, whether you already use Shopify, and your billing cadences, I can narrow this to one choice.

**Sources:**
- [Shopify: composable subscriptions](https://www.shopify.com/enterprise/blog/composable-subscriptions-shopify)
- [Shopify: subscription APIs](https://www.shopify.com/partners/blog/shopify-subscription-apis)
- [Swell: best subscription ecommerce platforms](https://www.swell.is/content/best-subscription-ecommerce-platforms)
- [Crystallize: subscription ecommerce platforms (2026)](https://crystallize.com/blog/subscription-ecommerce-platforms)
- [Recharge: choosing a subscription ecommerce platform](https://getrecharge.com/?p=16683)
- [Cratejoy vs. recurring billing apps](https://sell.cratejoy.com/?p=103690)
- [RevenueCat: can you use Stripe for in-app purchases?](https://www.revenuecat.com/blog/engineering/can-you-use-stripe-for-in-app-purchases)
- [Stripe: what is an in-app purchase?](https://stripe.com/en-jp/resources/more/what-is-an-in-app-purchase)
- [Apple Developer Forums: in-app purchases with Capacitor (currently using Stripe)](https://developer.apple.com/forums/thread/798017)