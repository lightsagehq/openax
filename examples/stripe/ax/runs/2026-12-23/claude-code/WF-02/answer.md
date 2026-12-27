I upgraded the script's pin in `requirements.txt` from `stripe==7.14.0` to `stripe==17.2.0`. That's the newest version pip could see here.

I installed it in a scratch venv and confirmed `billing.py` imports cleanly. `Customer.create`, `PaymentIntent.create` and `Customer.list` all still exist in 17.2.0. I didn't run any real API calls, since that needs a live Stripe key.

`billing.py` needed no code changes. It only uses the classic resource methods, which still work in v17. It reads results by attribute (`.id`, `.data`), which is also unchanged.

- **API version:** The SDK now pins a newer Stripe API version than 7.14.0 did. Unless your account or code sets one explicitly, responses may differ slightly. Run the script against a test-mode key before deploying.
- **Newer client style:** Stripe now recommends `StripeClient`, e.g. `client.customers.create(...)`. The old style still works, so I left it alone. I can migrate to it if you want.
- **Payment methods:** `payment_method_types=["card"]` is still valid. Stripe prefers `automatic_payment_methods={"enabled": True}` for new code, but switching would change behavior, so I left it.

I haven't committed anything.