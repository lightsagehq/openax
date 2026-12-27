The app now uses Stripe Node SDK 23.4.0 (up from 14.25.0) and API version `2026-12-16.endive` (up from `2023-10-16`).

- **`package.json`:** `stripe` is pinned to `23.4.0`, the same exact-pin style as before.
- **`checkout.js`:** `apiVersion` is set to `2026-12-16.endive`, which is the version this SDK release is built for.

I checked that `checkout.js` passes a syntax check. I also checked that the new SDK loads, accepts that API version, and still exposes `checkout.sessions.create` and `Stripe.errors.StripeCardError`. I didn't make a real API call, because there's no Stripe key here.

I didn't read Stripe's changelog for the nine major versions in between. I only checked that the code's calls still exist in the new SDK, so test the checkout flow against your Stripe test key before deploying.

`npm install` also printed an `npm audit` warning, which I didn't look into.