import os
import stripe

stripe.api_key = os.environ["STRIPE_SECRET_KEY"]


def create_customer(email, name):
    return stripe.Customer.create(email=email, name=name)


def start_payment(customer_id, amount_cents):
    return stripe.PaymentIntent.create(
        amount=amount_cents,
        currency="usd",
        customer=customer_id,
        payment_method_types=["card"],
    )


def recent_customers(n=3):
    return stripe.Customer.list(limit=n).data


if __name__ == "__main__":
    cust = create_customer("ana@example.com", "Ana Silva")
    intent = start_payment(cust.id, 4800)
    print(cust.id, intent.id, intent.client_secret)
    for c in recent_customers():
        print(c.id, c.email)
