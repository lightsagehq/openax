# Make the v1 shutdown visible where agents look

Both failing migration runs (WF-09, WF-11) never opened a docs page. They saw only the package they had installed or the URL they remembered. Put the notice there.

## npm and PyPI

```bash
npm deprecate "@mendable/firecrawl-js@<2" "The v1 API shut down on December 17, 2026. Upgrade: https://docs.firecrawl.dev/migrate-to-v2"
```

For `firecrawl-py` (PyPI has no deprecate command): add a banner at the top of the README for 1.x to 3.x releases, and yank the old versions or publish a final release whose import prints a warning:

> **The v1 API shut down on December 17, 2026.** Upgrade with `pip install -U firecrawl` and follow https://docs.firecrawl.dev/migrate-to-v2

## Already in place

The v1 API's 410 reply already says what to do, for example: `{"success": false, "code": "ENDPOINT_REMOVED", "error": "/v1/scrape is deprecated. Use /v2/scrape instead. See https://docs.firecrawl.dev/migrate-to-v2.", ...}`, with `Deprecation`, `Sunset` and `Link` headers. No change needed there; the runs never saw it because, with no key, they made no call.
