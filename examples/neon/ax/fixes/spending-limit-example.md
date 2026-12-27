# Draft: example for /docs/reference/api/organizations/set-organization-spending-limit

Fields come from that page (fetched 2026-12-23).

```bash
curl -X PUT "https://console.neon.tech/api/v2/organizations/$ORG_ID/billing/spending_limit" \
  -H "Authorization: Bearer $NEON_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"spending_limit_cents": 20000, "spending_limit_enabled": false}'
```

`spending_limit_cents` is in cents ($200 = 20000). `spending_limit_enabled: false` keeps email notifications only; omitting it defaults to suspension for new limits when available.

Also link this page from the plans, billing and [spending notifications](https://neon.com/docs/introduction/spending-notifications) pages under "Set a limit with the API".
