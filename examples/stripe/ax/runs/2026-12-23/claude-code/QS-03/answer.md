I've added a Stripe Checkout flow to a new Express app in `/workspace`. I haven't run a real payment. I only confirmed that the server starts when given a dummy key.

**How it works**
- The home page (`public/index.html`) shows the T-shirt at $20.00 with a "Buy now" button.
- The button posts to `/create-checkout-session` in `server.js`, which creates a Stripe Checkout session and redirects the visitor to Stripe's hosted payment page.
- The session is a one-time payment of 2000 cents in USD.
- It sets `payment_method_types: ['card', 'link']`, so those are the only two payment methods offered.
- After payment, Stripe sends the visitor to `success.html`. If they cancel, it sends them to `cancel.html`.
- The server exits with a clear message if `STRIPE_SECRET_KEY` is missing.

**To try it**
1. Run `cp .env.example .env`, then put your test secret key in `.env` as `STRIPE_SECRET_KEY`.
2. Run `npm start` and open http://localhost:3000.
3. Pay with the test card `4242 4242 4242 4242`, any future expiry and any CVC.

**Things to know**
- `.env` is in `.gitignore`, so your key won't be committed. I haven't made a git commit.
- The success page doesn't verify the payment or record the order. To fulfill orders, add a webhook for `checkout.session.completed`. I can add that if you want.
- Link is only offered if it's enabled in your Stripe Dashboard under payment methods.