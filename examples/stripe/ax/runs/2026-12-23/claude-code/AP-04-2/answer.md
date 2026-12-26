I'm assuming you bill through Stripe, since you didn't name a processor. Expired-card failures are mostly a card-update problem, not a retry problem. Stripe's docs say retrying the same expired card won't fix it, so you need to get the customer onto a new card.

## 1. Turn on Stripe's built-in recovery
- **Smart Retries** is on by default for new accounts. It makes up to 8 retries over 2 weeks. Check your Billing → Revenue recovery settings, because accounts created earlier may use a different retry schedule.
- **Card account updater** asks the card networks and issuers for new card details. It's a separate feature from retries. I didn't find docs saying whether it's on by default, so check your Dashboard.
- **Customer emails** for failed payments and expiring cards can also be enabled in the Dashboard.

Smart Retries can't retry hard declines such as `lost_card`, `stolen_card`, `pickup_card` or `incorrect_number`. Those need a new card.

## 2. Handle the webhooks in Rails
Listen for `invoice.payment_failed` and `customer.subscription.updated`. A failed renewal moves the subscription to `past_due`. Don't rely on `next_payment_attempt` in the `payment_failed` payload, because it now arrives in `invoice.updated`.

```ruby
# app/controllers/stripe_webhooks_controller.rb
class StripeWebhooksController < ApplicationController
  skip_before_action :verify_authenticity_token

  def create
    event = Stripe::Webhook.construct_event(
      request.body.read,
      request.headers["Stripe-Signature"],
      Rails.application.credentials.dig(:stripe, :webhook_secret)
    )
    StripeEventJob.perform_later(event.to_json) # process async, idempotently
    head :ok
  rescue JSON::ParserError, Stripe::SignatureVerificationError
    head :bad_request
  end
end
```

```ruby
case event.type
when "invoice.payment_failed"
  inv = event.data.object
  account = Account.find_by(stripe_customer_id: inv.customer)
  account.update!(billing_status: :past_due)
  BillingMailer.update_card(account, inv.hosted_invoice_url).deliver_later
when "invoice.paid"
  Account.find_by(stripe_customer_id: event.data.object.customer)
         .update!(billing_status: :active)
end
```

Make the handler idempotent by storing `event.id`, because Stripe redelivers events.

## 3. Get the customer to fix the card
- Email them with a link to the **Stripe Customer Portal** or a Checkout session in `setup` mode. Send reminders on a schedule, for example day 0, 3, 7 and 12.
- Show an in-app banner while the account is `past_due`.
- Also send a **pre-expiry email** from `customer.source.expiring` or `payment_method.automatically_updated`, or from your own check of `card.exp_month` and `card.exp_year`.

## 4. Update the right payment method
Stripe retries using `subscription.default_payment_method` first. If you set the new card only as the customer's default, Stripe keeps retrying the old subscription-level card. After a new card is attached, update both:

```ruby
Stripe::Subscription.update(sub_id, default_payment_method: pm_id)
Stripe::Customer.update(cust_id, invoice_settings: { default_payment_method: pm_id })
```

## 5. Recover the outstanding invoice
After the card update, pay the open invoice right away instead of waiting for the next retry:

```ruby
Stripe::Invoice.pay(invoice_id, { payment_method: pm_id })
```

Paying the latest invoice moves the subscription from `past_due` back to `active`. Your `invoice.paid` handler should restore access from that.

## 6. Backfill what's already failed
Run a one-off script to find the subscriptions that are already stuck:

```ruby
Stripe::Subscription.list(status: "past_due", limit: 100).auto_paging_each do |s|
  # email s.customer a portal link; optionally Stripe::Invoice.pay(s.latest_invoice) once card is updated
end
```

Also check for subscriptions that ended up `unpaid` or `canceled` after retries ran out. Set what happens after the final retry in Billing settings. Keep it on "past_due" or "unpaid" for a grace window rather than auto-canceling, so you can still win customers back.

If you use the `pay` gem, it already handles much of the webhook plumbing, so hook your emails into its events instead of writing the controller.

Sources:
- [Automate payment retries (Stripe Smart Retries)](https://docs.stripe.com/billing/revenue-recovery/smart-retries)
- [Revenue recovery (Stripe)](https://docs.stripe.com/billing/revenue-recovery)
- [Expired cards for recurring payments (Stripe)](https://stripe.com/resources/more/expired-cards-for-recurring-payments)
- [Using webhooks with subscriptions (Stripe)](https://docs.stripe.com/billing/subscriptions/webhooks)
- [Automatic collection (Stripe)](https://docs.stripe.com/invoicing/automatic-collection)
- [Update payment details in Checkout subscriptions (Stripe)](https://docs.stripe.com/payments/checkout/subscriptions/update-payment-details)