const express = require('express');
const Stripe = require('stripe');

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY, { apiVersion: '2026-12-16.endive' });
const app = express();
app.use(express.json());

app.post('/create-checkout-session', async (req, res) => {
  try {
    const session = await stripe.checkout.sessions.create({
      mode: 'payment',
      payment_method_types: ['card'],
      line_items: [
        { price_data: { currency: 'usd', product_data: { name: 'Pro license' }, unit_amount: 4900 }, quantity: 1 },
      ],
      success_url: 'http://localhost:3000/success',
      cancel_url: 'http://localhost:3000/cancel',
    });
    res.json({ url: session.url });
  } catch (err) {
    if (err instanceof Stripe.errors.StripeCardError) {
      return res.status(402).json({ error: err.message });
    }
    res.status(500).json({ error: 'checkout failed' });
  }
});

app.listen(3000);
