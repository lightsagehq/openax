**Short answer:** for a new app, the token expires. The lifetime depends on how you get the token.

Today is 2026-12-22. Shopify's changelog says new custom apps created on or after December 1, 2026 must use expiring offline tokens. Non-expiring tokens are still allowed only for custom apps created before that date.

**Option 1: OAuth install on the client's store (custom distribution)**
- You get an expiring offline token that lasts **1 hour** (`expires_in: 3600`), plus a `refresh_token`.
- You need to store both tokens and refresh the access token before it expires. Shopify recommends refreshing a few minutes early, and also refreshing when you get a 401.
- Each refresh returns a new refresh token, so save it every time. The old refresh token keeps working only until you use the new one, or for 30 days at most.
- Don't make concurrent refresh calls without a lock. Two parallel refreshes can leave you holding a stale refresh token.

**Option 2: Client credentials grant (Dev Dashboard)**
- You get a token that lasts **24 hours** (`expires_in: 86399`) and has no refresh token. When it expires, you request a new one with the same client ID and secret.
- This only works for stores in your own organization. A client's store outside your org returns `shop_not_permitted`. For a client's store, you'd normally need Option 1.
- Rotating the client secret invalidates the tokens issued under the old secret.

**What to build**
1. Keep the token, its expiry time and the refresh token (if any) in encrypted storage per shop. Keep the client secret in a secret manager.
2. Put token retrieval behind one function. It should refresh when the token is near expiry, and retry once on a 401.
3. Handle the uninstall webhook and refresh failures, which mean the merchant needs to reinstall.
4. You can opt in to Admin API token expiry to block requests that still use legacy non-expiring tokens.

**Caveats**
- My search results were summaries, and one passage was garbled. I haven't read the primary pages in full. Check the migration and expiring-token docs before you rely on exact details.
- The sources disagree on when public apps with non-expiring tokens get cut off (January 1 or April 1, 2027). That doesn't apply to a custom app for one client. It would matter if you later list the app publicly.
- I couldn't confirm the setup steps for a custom app created in the store admin. If you're creating one now, check which flow Shopify offers you.

Sources:
- [Use expiring offline access tokens](https://shopify.dev/docs/apps/build/security/credentials-and-data/use-expiring-offline-access-tokens)
- [Expiring offline access tokens required for new custom apps as of December 1, 2026](https://shopify.dev/changelog/expiring-offline-access-tokens-required-for-new-custom-apps-as-of-december-1-2026)
- [Migrate to expiring offline access tokens](https://shopify.dev/docs/apps/build/authentication-authorization/migrate-to-expiring-offline-access-tokens)
- [Token Expiry FAQ (Shopify community)](https://community.shopify.dev/t/token-expiry-faq/39223)
- [Client credentials grant](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/client-credentials-grant)
- [Offline access tokens](https://shopify.dev/docs/apps/build/authentication-authorization/access-token-types/offline-access-tokens)