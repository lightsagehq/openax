# Draft: AGENTS.md for Stripe SDK and CLI users

Where to publish: the root of the sample repos and `https://docs.stripe.com/llms.txt`. Every command and name below comes from pages fetched on 2026-12-23.

````markdown
# Stripe for coding agents

Docs: https://docs.stripe.com · Markdown index: https://docs.stripe.com/llms.txt

## Install

- Node: `npm install stripe` (current major 23)
- Python: `pip install stripe` (current major 17)
- CLI: `curl -fsSL https://cli.stripe.com/install.sh | sh` or `npm install -g @stripe/cli`

## Do

- Read the secret key from `STRIPE_SECRET_KEY`; never put it in client code.
- Verify webhooks with the raw request body: `stripe.webhooks.constructEvent` (Node), `stripe.Webhook.construct_event` (Python). Parse JSON after verifying.
- Limit payment methods with `allowed_payment_method_types`.
- In Python, call services on a client: `client.v1.customers.create(params={...})`.
- Forward webhooks locally with an event selection: `stripe listen --all-snapshot --forward-to localhost:4242/webhook`.

## Don't

- Don't send `payment_method_types` (removed in stripe-node 23 and stripe-python 16).
- Don't use `Stripe.ErrorType` (removed in stripe-node 23); use `Stripe.errors`.
- Don't run `stripe listen --forward-to ...` with no `--events`, `--all-snapshot` or `--all-thin`.
- Don't install the CLI with `npm install -g stripe`; that is the Node SDK.
````
