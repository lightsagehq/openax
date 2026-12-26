I'm assuming you use Stripe, since you didn't name a processor. If you use something else, the approach is the same (an embedded or on-site payment form), but the code below won't apply.

## The fix

Stop redirecting to Stripe's hosted page and render Stripe's checkout form inside your own page. Stripe calls this **embedded Checkout**. It runs in an iframe from Stripe, so card data never touches your server and your PCI scope stays small. The current form also includes Link autofill and wallet payment methods, which should fix the dated-form problem. Branding (colors and fonts) is set in the Stripe Dashboard.

If you want full control of the layout, Stripe also offers a custom checkout page built on the Payment Element. Embedded Checkout is less work, so I'd start there.

## Implementation (App Router)

```bash
npm install stripe @stripe/stripe-js @stripe/react-stripe-js
```

Add your keys to `.env`:
```
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=pk_...
STRIPE_SECRET_KEY=sk_...
```

**`lib/stripe.ts`**
```ts
import 'server-only'
import Stripe from 'stripe'
export const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!)
```

**`app/actions/stripe.ts`** is a server action that creates the session:
```ts
'use server'
import { headers } from 'next/headers'
import { stripe } from '@/lib/stripe'

export async function fetchClientSecret() {
  const origin = (await headers()).get('origin')
  const session = await stripe.checkout.sessions.create({
    ui_mode: 'embedded_page',            // was `hosted` before; see note below
    mode: 'payment',
    line_items: [{ price: 'price_XXX', quantity: 1 }], // build from your cart, server-side
    return_url: `${origin}/return?session_id={CHECKOUT_SESSION_ID}`,
    automatic_tax: { enabled: true },
  })
  return session.client_secret!
}
```

**`app/checkout/checkout-form.tsx`**
```tsx
'use client'
import { loadStripe } from '@stripe/stripe-js'
import { EmbeddedCheckoutProvider, EmbeddedCheckout } from '@stripe/react-stripe-js'
import { fetchClientSecret } from '../actions/stripe'

const stripePromise = loadStripe(process.env.NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY!)

export default function CheckoutForm() {
  return (
    <EmbeddedCheckoutProvider stripe={stripePromise} options={{ fetchClientSecret }}>
      <EmbeddedCheckout />
    </EmbeddedCheckoutProvider>
  )
}
```

**`app/checkout/page.tsx`** renders `<CheckoutForm />`. Point your pay button at `/checkout` with a normal `<Link>` instead of at the Stripe URL.

**`app/return/page.tsx`** is where customers land after paying:
```tsx
import { redirect } from 'next/navigation'
import { stripe } from '@/lib/stripe'

export default async function Return({ searchParams }: { searchParams: Promise<{ session_id: string }> }) {
  const { session_id } = await searchParams
  const session = await stripe.checkout.sessions.retrieve(session_id)
  if (session.status === 'open') redirect('/checkout')
  if (session.status === 'complete')
    return <p>Thanks! A confirmation will be sent to {session.customer_details?.email}.</p>
  return null
}
```

## Things to watch

- **`ui_mode` value:** Stripe's current Next.js quickstart uses `embedded_page`. Older tutorials, such as the DEV Community ones, use `'embedded'`. If you copy older code and get an API error, this is why. Check the [API reference](https://docs.stripe.com/api/checkout/sessions/create#create_checkout_session-ui_mode) for your Stripe API version.
- **`return_url`:** Use it instead of `success_url` and `cancel_url`, which are for hosted mode. The `{CHECKOUT_SESSION_ID}` placeholder is filled in by Stripe.
- **Pricing:** Build `line_items` on the server from your own product data. Never trust prices sent from the client.
- **Fulfillment:** Do it from a webhook (`checkout.session.completed`), not the return page. Customers can close the tab before they reach it.
- **Testing:** Use card `4242 4242 4242 4242`. Use `4000 0025 0000 3155` to test 3DS.
- **Nesting:** Don't put the embedded form inside another iframe. Some payment methods need to redirect.

I didn't run this code. I took it from Stripe's quickstart and adapted it, so test it in Stripe's test mode first.

Sources:
- [Embed a checkout page in your site (Next.js quickstart)](https://docs.stripe.com/checkout/embedded/quickstart?client=next)
- [Build a custom checkout page (Payment Element)](https://docs.stripe.com/payments/quickstart?client=next)
- [Accepting payments with Stripe hosted and embedded checkout in Next.js (DEV Community)](https://dev.to/thatanjan/accepting-payments-with-stripe-hosted-and-embedded-checkout-in-nextjs-2jm2)
- [The ultimate guide to Stripe + Next.js, 2026 edition (DEV Community)](https://dev.to/sameer_saleem/the-ultimate-guide-to-stripe-nextjs-2026-edition-2f33)