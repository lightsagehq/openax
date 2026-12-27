The simplest route is **Stripe Checkout (hosted)**. Your server creates a Checkout Session and redirects the customer to a Stripe-hosted payment page. Stripe handles the card form, validation, 3D Secure and PCI scope, so card data never touches your server.

## 1. Install

```bash
npm install express stripe
```

## 2. Create a session and redirect

```js
const express = require('express');
const Stripe = require('stripe');

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);
const app = express();

app.post('/create-checkout-session', async (req, res) => {
  const session = await stripe.checkout.sessions.create({
    mode: 'payment', // one-time payment (vs 'subscription' or 'setup')
    line_items: [{
      price_data: {
        currency: 'usd',
        product_data: { name: 'T-shirt' },
        unit_amount: 2000, // $20.00, in cents
      },
      quantity: 1,
    }],
    success_url: 'http://localhost:3000/success?session_id={CHECKOUT_SESSION_ID}',
    cancel_url: 'http://localhost:3000/cancel',
  });

  res.redirect(303, session.url);
});

app.listen(3000);
```

On the front end, a plain form is enough:

```html
<form action="/create-checkout-session" method="POST">
  <button type="submit">Pay</button>
</form>
```

## 3. Fulfil the order with a webhook

Don't trust the success redirect to mark an order as paid, because users can close the tab or navigate straight to the URL. Listen for `checkout.session.completed` instead. The webhook route needs the **raw** body for signature verification, so register it before `express.json()`:

```js
app.post('/webhook', express.raw({ type: 'application/json' }), (req, res) => {
  let event;
  try {
    event = stripe.webhooks.constructEvent(
      req.body,
      req.headers['stripe-signature'],
      process.env.STRIPE_WEBHOOK_SECRET
    );
  } catch (err) {
    return res.status(400).send(`Webhook Error: ${err.message}`);
  }

  if (event.type === 'checkout.session.completed') {
    const session = event.data.object;
    // Mark the order as paid in your DB, send a receipt, etc.
  }
  res.sendStatus(200);
});
```

For local testing, run `stripe listen --forward-to localhost:3000/webhook` with the Stripe CLI. It prints the webhook secret to use.

## Tips

- Use test keys (`sk_test_...`) and the test card `4242 4242 4242 4242` while developing.
- Keep keys in environment variables, never in the repo.
- Take prices from your own server or database, never from the client request.
- If you later want the form embedded in your own page, Stripe offers an embedded Checkout and a custom Payment Element flow. Hosted Checkout is the least code.
- The quickstart pages I found didn't show an Express-specific example. The code above is the standard stripe-node usage adapted to Express.

Sources:
- [Stripe: Build a Stripe-hosted checkout page](https://docs.stripe.com/checkout/quickstart)
- [Stripe quickstart (client=html variant)](https://docs.stripe.com/checkout/quickstart?client=html)
- [Stripe quickstart (server=node variant)](https://docs.stripe.com/checkout/quickstart?server=node)
- [stripe-samples checkout-one-time-payments](https://github.com/matzayonc/checkout-one-time-payments)