I haven't confirmed a fix, because I couldn't reproduce your actual error here. There's no `FIRECRAWL_API_KEY` in this environment, so I couldn't make any live Firecrawl calls.

I checked the calls in `sync.js` against the installed SDK (1.19.0). The method names and signatures for `batchScrapeUrls`, `search` and `crawlUrl` are correct. So the crash probably comes from the runtime, not a wrong API call.

I hardened `sync.js` against the likely causes:
- **Missing key:** it now exits with a clear message. Before, it crashed inside the SDK with `No API key provided` (401).
- **Unguarded fields:** `doc.metadata.sourceURL`, `doc.markdown.length` and `.data` were dereferenced without checks. A page that fails to scrape would have thrown a `TypeError`. These now use optional chaining.
- **Missing success checks:** `search` and `crawl` never checked `success`. They do now.
- **One failure killing the run:** each step is wrapped, so a failure prints the step name, the HTTP status and the message. The other steps still run, and the exit code is 1.

`npm install` also created an untracked `package-lock.json`. Keep it or delete it, as you prefer. I haven't committed anything.

Please run it with a valid key and paste the error if it still fails. The step label and HTTP status in the new output should show which call is failing. For example, a 402 or 429 would be a credits or rate-limit problem, not a code bug.