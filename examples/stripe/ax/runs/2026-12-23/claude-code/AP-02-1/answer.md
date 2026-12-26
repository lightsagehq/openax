**Short answer:** it depends first on *what you sell*, and only second on which provider you pick.

## 1. Digital goods or physical goods and services?

- **Physical goods or real-world services** (rides, food, tickets, retail): Apple and Google don't require their billing. Use a payment service provider (PSP) directly. This is the case your question is really about.
- **Digital goods or subscriptions** (premium features, content, credits): Apple and Google generally require their in-app billing. Your PSP then only matters for web checkout and for the external-payment options that are opening up. The search results say:
  - **US (Apple):** You can link out to web checkout, but you must still offer IAP alongside it. The commission on those sales is unsettled after the Epic litigation. Check Apple's current terms.
  - **EU (Apple):** Several payment paths are available, each with different fees. Your choice generally locks in for 12 months.
  - **Google Play:** Its billing-choice program started in the UK and EEA on June 30, 2026. Australia and Japan follow on September 30, 2026. Availability varies by market.
  
  Fees and rules differ by country and change often, so confirm them on Apple's and Google's official pages.

## 2. Choosing a provider

The sources I found are mostly vendor blogs, so treat the numbers as indicative.

| Option | Fits when | Trade-offs |
|---|---|---|
| **Stripe** | You want the best developer experience and mobile SDKs, and want to start quickly. | Local-method coverage varies by country. Check that your 20 countries are supported, especially outside Europe and North America. You handle tax and VAT yourself, for example with Stripe Tax. |
| **Adyen** | You have enterprise-scale volume and want direct local acquiring and 200+ methods. | Heavier onboarding, and it suits larger volumes. |
| **Checkout.com** | You sell heavily in the Middle East, APAC, or Europe. | Pricing is negotiated. |
| **Paddle** (merchant of record) | You sell digital products or SaaS and don't want to handle tax and compliance. | It is the legal seller. The fee is higher, about 5% + $0.50. |
| **Mollie** | You are Europe-focused (iDEAL, Bancontact, SEPA). | Regional. |

## My recommendation

- **Start with Stripe** if you're a small or mid-size team. Check its payment-method list against your 20 countries.
- **Move to Adyen or Checkout.com** if your volume is large, or if Stripe lacks a method that matters in your key markets, such as Pix in Brazil, UPI in India, or iDEAL in the Netherlands.
- **Consider Paddle** if you sell digital goods and don't want to register for VAT and sales tax in 20 jurisdictions.
- **Use a PSP abstraction layer** if you may switch later or run multiple providers. Keep your own payment-intent layer rather than coupling to one provider's SDK.

## Before you decide

1. Make a country-by-method matrix of the top local methods in each of your 20 countries. Check each provider against it.
2. Compare effective rates for your average ticket size, including FX and local-method fees.
3. Find out who is liable for tax and VAT.
4. Check payout currencies and settlement timing.

If you tell me your 20 countries and whether you sell digital or physical goods, I can narrow this down.

**Sources:**
- [Stripe alternatives and competitors 2026 (DEV Community)](https://dev.to/onsen/stripe-alternatives-and-competitors-2026-hnl)
- [Best Stripe alternatives for enterprise businesses (Adyen)](https://www.adyen.com/en_GB/knowledge-hub/stripe-alternatives)
- [Which international payment gateway should developers choose in 2026 (DEV Community)](https://dev.to/nishilbhave/which-international-payment-gateway-should-developers-choose-in-2026-5efo)
- [Local payment methods (Paddle)](https://www.paddle.com/blog/local-payment-methods)
- [Best Stripe alternatives in 2026 (Rework)](https://resources.rework.com/tools/erp-finance/best-stripe-alternatives)
- [Apple changes US App Store rules to allow external payment links (TechCrunch)](https://techcrunch.com/2025/05/02/apple-changes-us-app-store-rules-to-let-apps-redirect-users-to-their-own-websites-for-payments)
- [Apple again changes EU App Store rules and fees (MacRumors)](https://www.macrumors.com/2025/06/26/app-store-eu-rule-change-dma)
- [Alternative payments in the App Store (Adapty)](https://adapty.io/blog/alternative-payments-in-the-app-store)
- [Play expanded billing (Android Developers Blog)](https://android-developers.googleblog.com/2026/06/play-expanded-billing.html)