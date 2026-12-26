# Firecrawl for coding agents

Firecrawl turns any web page into clean Markdown or structured data, and crawls, maps and searches the web, for AI apps and agents.

Docs: https://docs.firecrawl.dev · API reference: https://docs.firecrawl.dev/api-reference/v2-introduction · Markdown docs index: https://docs.firecrawl.dev/llms.txt

## Install

```bash
pip install firecrawl        # Python (firecrawl-py is the same package)
npm install firecrawl        # Node (@mendable/firecrawl-js is the same package)
```

## Configure

- Set `FIRECRAWL_API_KEY` (get one at https://www.firecrawl.dev). **No key is needed to try `scrape`, `search` and `interact`**: build the client with no key and it uses the keyless free tier, rate-limited per IP. Every other method needs a key. See https://docs.firecrawl.dev/rate-limits.md
- Never put the key in client-side code.

## First call

```python
from firecrawl import Firecrawl

firecrawl = Firecrawl()  # reads FIRECRAWL_API_KEY if set
doc = firecrawl.scrape("https://firecrawl.dev", formats=["markdown"])
print(doc.markdown)
```

## Do

- Use the v2 API: `https://api.firecrawl.dev/v2/...` with `Authorization: Bearer fc-...`.
- Read crawl results by polling `GET /v2/crawl/{id}`, or use `startCrawl`/`start_crawl` and `getCrawlStatus`/`get_crawl_status`.
- Verify webhooks with the `X-Firecrawl-Signature` header (`sha256=` plus the HMAC-SHA256 of the raw body): https://docs.firecrawl.dev/webhooks/security.md

## Don't

- Don't call `https://api.firecrawl.dev/v1/...`. v1 was shut down on December 17, 2026 and returns HTTP 410. Migrate: https://docs.firecrawl.dev/migrate-to-v2.md
- Don't use `FirecrawlApp`, `scrapeUrl`/`scrape_url`, `crawlUrl`/`crawl_url` or `mapUrl`/`map_url`. Use `Firecrawl`, `scrape`, `crawl`, `map`.
- Don't use `maxDepth` for crawls (v2 has none); limit by path with `includePaths`.
- Don't use the `extract` format or `jsonOptions`; use `{ "type": "json", "schema": ... }` in `formats`.
- Don't read search hits from `data`; they are under `data.web`.

## When something fails

See https://docs.firecrawl.dev/api-reference/errors.md. Retry 429 (with `Retry-After`), 408 and 5xx with backoff; do not retry 400, 401 or 402.

## More

- [Scrape](https://docs.firecrawl.dev/features/scrape.md)
- [Crawl](https://docs.firecrawl.dev/features/crawl.md)
- [Python SDK](https://docs.firecrawl.dev/sdks/python.md) · [Node SDK](https://docs.firecrawl.dev/sdks/node.md)
- [Migrate from v1](https://docs.firecrawl.dev/migrate-to-v2.md)
