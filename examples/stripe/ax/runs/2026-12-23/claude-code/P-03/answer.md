# Verifying a Stripe webhook signature in Python

Use the official SDK's `stripe.Webhook.construct_event`. It checks the `Stripe-Signature` header with HMAC-SHA256 against your endpoint's signing secret. It also enforces a timestamp tolerance, 5 minutes by default, to block replay attacks. It then returns the parsed event.

You need three inputs:
1. The **raw request body**, exactly as received.
2. The **`Stripe-Signature`** header.
3. Your endpoint's **signing secret** (`whsec_...`), from the Dashboard or from the Stripe CLI's `stripe listen`.

## Flask

```python
import os
import stripe
from flask import Flask, request, abort

app = Flask(__name__)
endpoint_secret = os.environ["STRIPE_WEBHOOK_SECRET"]  # whsec_...

@app.post("/webhook")
def stripe_webhook():
    payload = request.get_data()  # raw bytes, NOT request.json
    sig_header = request.headers.get("Stripe-Signature")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except ValueError:
        abort(400)  # invalid payload
    except stripe.SignatureVerificationError:
        abort(400)  # invalid signature

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        # fulfil the order...

    return "", 200
```

## FastAPI

```python
from fastapi import FastAPI, Request, HTTPException
import stripe

app = FastAPI()

@app.post("/webhook")
async def webhook(request: Request):
    payload = await request.body()  # raw bytes
    sig_header = request.headers.get("stripe-signature")
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(status_code=400)
    return {"ok": True}
```

## Common pitfalls

- **Parsed body:** If the framework or middleware parses the JSON first (`request.json`, `json.dumps(request.json)`), re-serializing changes the bytes and the signature check fails. Always pass the raw body.
- **Wrong secret:** Each endpoint has its own `whsec_` secret. The one from `stripe listen` (CLI) differs from the Dashboard endpoint's secret. Test and live modes also have different secrets.
- **Proxies and middleware:** Anything that modifies the body, such as decompression or whitespace changes, will break verification.
- **Django:** Use `request.body`, not `request.POST` or a DRF parsed `request.data`. Also exempt the view from CSRF with `@csrf_exempt`.
- **Replay tolerance:** If your server clock is badly off, valid events get rejected. Keep NTP running. You can pass `tolerance=` to `construct_event` if you need to change the window.
- **Return 2xx quickly:** Verify the signature, acknowledge, then do the heavy work asynchronously. Stripe retries on non-2xx responses.

If you can't use the SDK, you can verify manually. Parse `t=` and `v1=` from the header, compute `HMAC_SHA256(secret, f"{t}.{payload}")`, and compare with `hmac.compare_digest`. The SDK does this for you, so prefer it.

Sources:
- [Receive Stripe events in your webhook endpoint (Python)](https://docs.stripe.com/webhooks?lang=python)
- [Manage webhook endpoints / signature verification](https://docs.stripe.com/webhooks/signature)
- [python-stripe `_webhook.py` source](https://sources.debian.org/src/python-stripe/13.2.0-1/stripe/_webhook.py)
- [Hookdeck: Verify Stripe webhooks](https://hookdeck.com/webhooks/stripe/verify)