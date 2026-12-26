# Forwarding Stripe webhooks to localhost

## 1. Install the CLI and log in

```bash
# macOS
brew install stripe/stripe-cli/stripe

# then
stripe login
```

`stripe login` opens a browser to link the CLI to your Stripe account. On Linux or Windows, use the install options in the Stripe CLI docs.

## 2. Start forwarding

Run this with your local server already running:

```bash
stripe listen --forward-to localhost:4242/webhooks
```

Change the port and path to match your webhook route. The CLI prints a ready message with a **webhook signing secret** that starts with `whsec_...`. You don't need to create an endpoint in the Dashboard.

## 3. Use the CLI's signing secret

Set that `whsec_...` value as your endpoint secret (for example `STRIPE_WEBHOOK_SECRET`) so signature verification passes. The secret from a Dashboard-registered endpoint won't work for CLI-forwarded events. The CLI's secret stays the same between restarts of `stripe listen`.

Your handler needs the **raw request body** for `stripe.webhooks.constructEvent(...)` or the equivalent in your language. If a JSON body parser runs first, verification fails.

## 4. Trigger a test event

In a second terminal:

```bash
stripe trigger payment_intent.succeeded
```

The event shows up in the `listen` output, and your server receives it.

## Useful options

- **Filter events:** `stripe listen --events payment_intent.succeeded,checkout.session.completed --forward-to localhost:4242/webhooks`
- **Reuse a Dashboard endpoint's config:** `stripe listen --load-from-webhooks-api --forward-to localhost:4242`. This mirrors the events and paths of your registered endpoints.
- **Print the secret only:** `stripe listen --print-secret`

## Common problems

- **Signature errors:** You're using the wrong secret (Dashboard instead of CLI), or the body has been parsed or modified before verification.
- **Connection refused:** Your server isn't running, or the port or path is wrong.
- **Wrong account or mode:** Re-run `stripe login`. The CLI uses test mode by default.

Sources:
- [Stripe CLI `listen` reference](https://docs.stripe.com/cli/listen)
- [Use the Stripe CLI](https://docs.stripe.com/stripe-cli/use-cli)
- [stripe-cli wiki: Listen command](https://github.com/stripe/stripe-cli/wiki/Listen-command)
- [Stripe docs: Handling payment events](https://docs.stripe.com/payments/handling-payment-events?lang=node)
- [Stripe CLI on GitHub](https://github.com/stripe/stripe-cli)