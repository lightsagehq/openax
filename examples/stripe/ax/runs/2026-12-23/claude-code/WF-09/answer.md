I couldn't create the customers because the Stripe CLI isn't authenticated, so none of the three were created. Each `stripe customers create` call failed with an authentication prompt.

To fix that, do one of these:
- **Run `stripe login`** and open the browser URL it prints. You'll need to complete this step yourself.
- **Set `STRIPE_API_KEY`** to your test secret key (`sk_test_...`). It's safer to export it in your shell than to paste it here.

Once that's done, tell me and I'll run it. I'll create these three customers in test mode, with the city stored as `address[city]`:
- Ana Silva, ana@example.com, Lisbon
- Li Wei, li@example.com, Shenzhen
- Omar Haddad, omar@example.com, Amman