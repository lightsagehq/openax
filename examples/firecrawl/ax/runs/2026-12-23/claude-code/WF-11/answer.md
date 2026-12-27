I added two routes to `server.js`. I only checked that the file parses (`node --check`). I haven't run it or called Firecrawl.

- **`POST /crawl`** takes `{ "url": "https://...", "limit": 50 }`. `limit` is optional. It checks the URL and `limit`, then starts the crawl. It returns `202` with `{ id, statusUrl }`.
- **`GET /crawl/:id`** returns `{ id, status, completed, total, creditsUsed, expiresAt }`. `status` is `scraping`, `completed`, `failed` or `cancelled`. Use `completed` and `total` for progress. It leaves out the scraped page data, so the response stays small.

I called Firecrawl's v1 REST API with Node's built-in `fetch` rather than adding the SDK. I wrote the endpoints and response fields from memory, so check them against the current Firecrawl docs.

- **Config:** set `FIRECRAWL_API_KEY`. `FIRECRAWL_API_URL` is optional if you self-host.
- **Errors:** a missing key returns `500`, and a bad request returns `400`. An unknown crawl id returns `404`, and other Firecrawl failures return `502`.

I didn't add a route to fetch the crawled pages. I can add one, or switch to the SDK, if you want.