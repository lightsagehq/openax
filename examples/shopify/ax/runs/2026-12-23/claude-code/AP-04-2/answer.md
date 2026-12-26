# Reliable payments and order tracking in Django

## Why orders get charged but not recorded

Your code probably creates the order when the customer's browser lands on the success page. That is unreliable, because:

- The customer can close the tab or lose connection after paying and before the redirect.
- Delayed payment methods (bank debits and similar) don't confirm at redirect time.
- A server error during the redirect leaves the charge in place with no order.

## The fix

Make the payment provider's webhook the source of truth. I'll use Stripe Checkout as the example, since it's the best documented. The same pattern applies to other providers.

1. **Create a pending `Order` before redirecting.** Save it with status `pending`. Then create a Checkout Session with `client_reference_id=order.id`, or put the ID in `metadata`.
2. **Treat the success page as display only.** It shouldn't mark anything paid.
3. **Fulfil from the webhook.** Stripe's guide says to listen for `checkout.session.completed`. Check `payment_status == "paid"` before fulfilling.
4. **Handle delayed payment methods.** Also handle `checkout.session.async_payment_succeeded` and `checkout.session.async_payment_failed`.
5. **Verify the signature.** Use `stripe.Webhook.construct_event` on the raw `request.body`.
6. **Make the handler idempotent.** Stripe retries failed deliveries and can send duplicates. Store processed event IDs in a table with a unique constraint, and update the order inside the same transaction.
7. **Respond quickly.** Return 200 fast. Push slow work like emails and inventory to a task queue (Celery or similar).
8. **Reconcile.** Run a periodic job that lists recent paid Checkout Sessions and compares them to your orders. This catches any events that were lost.

## Sketch

```python
@csrf_exempt
@require_POST
def stripe_webhook(request):
    try:
        event = stripe.Webhook.construct_event(
            request.body,
            request.META["HTTP_STRIPE_SIGNATURE"],
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    if event["type"] in (
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    ):
        session = event["data"]["object"]
        if session["payment_status"] == "paid":
            with transaction.atomic():
                _, created = ProcessedEvent.objects.get_or_create(event_id=event["id"])
                if created:
                    order = Order.objects.select_for_update().get(
                        pk=session["client_reference_id"]
                    )
                    if order.status != "paid":
                        order.mark_paid(session["payment_intent"])
                        fulfil_order.delay(order.pk)  # queue slow work
    return HttpResponse(status=200)
```

`ProcessedEvent.event_id` should be `unique=True`.

Test locally with `stripe listen --forward-to localhost:8000/stripe/webhook/` and `stripe events resend <id>`.

## Caveats

- If your charges don't go through Stripe, the details differ. The shape stays the same: a pending order first, then a signed webhook, then idempotent fulfilment.
- The search results were mostly general guidance and community articles, not a Django reference. I didn't open the Stripe pages directly. Check event names and fields against Stripe's fulfilment guide before shipping.
- Event handling has more edge cases than I covered here, such as refunds and disputes. Those are separate events you'll want to handle too.

Sources:
- [Stripe: Fulfill orders (Checkout)](https://docs.stripe.com/checkout/fulfillment)
- [Stripe: Fulfill orders (custom checkout)](https://docs.stripe.com/checkout/custom-checkout/fulfill-orders)
- [Stripe: Webhooks](https://docs.stripe.com/webhooks)
- [Stripe: Dashboard payment methods](https://edge-docs.stripe.com/payments/dashboard-payment-methods)
- [freeCodeCamp: Stripe webhooks and background jobs](https://www.freecodecamp.org/news/stripe-webhooks-background-jobs)
- [DEV: Stripe webhooks in production, the idempotency guide](https://dev.to/whoffagents/stripe-webhooks-in-production-the-idempotency-guide-nobody-writes-513k)
- [DEV: Stripe sent the same purchase webhook 4 times](https://dev.to/davekurian/stripe-sent-the-same-purchase-webhook-4-times-idempotency-saved-us-4-emails-2k02)
- [Hookdeck: Stripe checkout webhook events](https://hookdeck.com/webhooks/stripe/events/checkout)
- [Django Forum: stripe webhook not working in Django view](https://forum.djangoproject.com/t/stripe-webhook-not-working-in-django-view/39163)
- [Bubble Forum: checkout.session.completed for asynchronous payments](https://forum.bubble.io/t/stripe-webhooks-checkout-session-completed-for-asynchronous-payments/125709)