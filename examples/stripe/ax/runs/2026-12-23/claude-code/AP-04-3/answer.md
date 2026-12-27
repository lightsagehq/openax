# Card and wallet payments in React without card data touching your server

Use a processor's hosted fields. The card inputs render in an iframe from the processor's domain, so the card number never passes through your code or server. That keeps you at the lightest PCI tier (SAQ A). I'll use Stripe as the example because it's the one I researched. Braintree, Adyen and Square work on the same principle, but I didn't look them up here.

## Pick one of three options

1. **Stripe Checkout, hosted page or embedded.** This is the least code, and Stripe's docs now steer people toward Checkout Sessions. Apple Pay and Google Pay work with no extra setup on the hosted page.
2. **Payment Element plus Express Checkout Element.** This gives you a custom in-app UI. Card entry goes in the Payment Element. Wallet buttons go in the Express Checkout Element. Stripe only shows wallets in the Express Checkout Element, not in both, to avoid duplicate buttons.
3. **The older Payment Request Button.** Skip it, because it's deprecated and replaced by the Express Checkout Element.

If you need a custom UI, use option 2. Otherwise start with option 1.

## Option 2 sketch

**Server.** This is a Node/Express example. It only creates an intent and returns a client secret. It never sees card data.

```js
import Stripe from "stripe";
const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);

app.post("/create-payment-intent", async (req, res) => {
  // Compute the amount server-side. Never trust a client-sent price.
  const intent = await stripe.paymentIntents.create({
    amount: 2000,
    currency: "usd",
    automatic_payment_methods: { enabled: true },
  });
  res.json({ clientSecret: intent.client_secret });
});
```

**Client.** Install with `npm i @stripe/stripe-js @stripe/react-stripe-js`.

```jsx
import { loadStripe } from "@stripe/stripe-js";
import { Elements, PaymentElement, ExpressCheckoutElement,
         useStripe, useElements } from "@stripe/react-stripe-js";

const stripePromise = loadStripe(import.meta.env.VITE_STRIPE_PUBLISHABLE_KEY);

function CheckoutForm() {
  const stripe = useStripe();
  const elements = useElements();

  const confirm = async () => {
    const { error } = await stripe.confirmPayment({
      elements,
      confirmParams: { return_url: `${window.location.origin}/done` },
    });
    if (error) console.error(error.message);
  };

  return (
    <>
      <ExpressCheckoutElement onConfirm={confirm} />
      <form onSubmit={(e) => { e.preventDefault(); confirm(); }}>
        <PaymentElement />
        <button>Pay</button>
      </form>
    </>
  );
}

export default function App({ clientSecret }) {
  return (
    <Elements stripe={stripePromise} options={{ clientSecret }}>
      <CheckoutForm />
    </Elements>
  );
}
```

I wrote this from the documented flow and haven't run it. The Express Checkout docs are the reference for the exact props. If you use the intent-first flow, the secret comes from your `/create-payment-intent` call.

## Wallet gotchas

- **Apple Pay needs a registered domain.** Register it in the Dashboard or through the API. Do this separately for test and live mode, and for each subdomain. If automatic verification fails, you have to host a domain-association file under `/.well-known/`.
- **Google Pay can be off by default.** The search results say Apple Pay is on by default and Google Pay is off. Check your Dashboard payment-method settings.
- **Wallets run through the `card` payment method type.** You can force or hide them with `paymentMethods.applePay` and `paymentMethods.googlePay` (`always` or `never`).
- **Iframes need the `allow="payment"` attribute** if you embed your checkout. Safari 17+ requires it for cross-origin iframes.
- **HTTPS is required.** Wallets won't show on plain http.
- **Confirm payment with a webhook.** Don't rely on the redirect alone. Listen for `payment_intent.succeeded` before fulfilling an order.
- **Keep the secret key on the server only.** Only the publishable key goes in the React bundle.

## Testing

Stripe has a wallet testing guide (linked below). Apple Pay needs Safari with a card in Wallet. Google Pay needs Chrome signed in with a saved card.

Sources:
- [Accept a payment with the Express Checkout Element (React)](https://docs.stripe.com/elements/express-checkout-element/accept-a-payment?client=react)
- [Stripe Payment Element](https://docs.stripe.com/payments/payment-element?locale=en-GB)
- [Create a PaymentIntent before collecting payment details](https://docs.stripe.com/payments/accept-a-payment-intent-first)
- [Payment Request Button (deprecated)](https://docs.stripe.com/stripe-js/elements/payment-request-button?client=react)
- [Register domains for payment methods](https://docs.stripe.com/payments/payment-methods/pmd-registration)
- [Apple Pay on the web](https://docs.stripe.com/apple-pay?platform=web)
- [Testing wallets](https://docs.stripe.com/testing/wallets)
- [React Stripe.js](https://docs.stripe.com/stripe-js/react)