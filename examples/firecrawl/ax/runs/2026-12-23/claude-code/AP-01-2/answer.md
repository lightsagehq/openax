**Use Crawlee.** 5,000 pages a week is small, about 0.5 requests per minute averaged over the week, or a few minutes of work at modest concurrency. Throughput isn't a concern. The things that matter at this scale are retries, deduplication, rate limiting, and resumability. Crawlee provides all of them, so you don't have to build them yourself.

**Pick the crawler class by how the docs are rendered:**

- **`CheerioCrawler`** is for static HTML, which covers most documentation sites such as Docusaurus, MkDocs, Sphinx, and the like. It makes plain HTTP requests and parses with Cheerio. It's fast and cheap, and it needs no browser.
- **`PlaywrightCrawler`** is for client-rendered docs, such as SPAs that load content with JavaScript. It's heavier on CPU, memory, and Docker image size.

All the crawler classes share the same interface, so you can start with Cheerio and switch to Playwright for particular sites without rewriting your crawl logic. A quick test: `curl` a page and check whether the content is in the raw HTML. If it is, use Cheerio. One of the sources I found describes a test where Cheerio returned 0 results on a JS-rendered page while Playwright returned 10.

**Why not the alternatives:**

- **Cheerio + `fetch`/axios by hand:** this works for a one-off script. For a weekly job, you'd end up writing your own queue, retry logic, concurrency control, and dedup.
- **Raw Playwright or Puppeteer:** these are good tools, but they're only needed when you must render JavaScript. Crawlee wraps them anyway.

**Practical tips for a weekly job:**

1. Check for a `sitemap.xml` first. Crawlee has sitemap-loading utilities, and a sitemap is more reliable than link-following for docs.
2. Set `maxConcurrency` and `maxRequestsPerMinute` so you don't hammer the sites, and respect `robots.txt`.
3. Persist the request queue and dataset (the default is local storage) so a failed run can resume.
4. Store `ETag`/`Last-Modified` or a content hash per URL, so weekly runs can skip unchanged pages.
5. Run it as a cron job or scheduled container. For Playwright, use the official Playwright Docker image.

**Starter:**
```bash
npx crawlee create my-crawler   # scaffolds a project
# or
npm install crawlee             # add playwright if you need PlaywrightCrawler
```

**Caveats:** most of the comparisons I found are secondary blog posts, not benchmarks. I also saw conflicting Node.js version requirements: Crawlee's quick start says Node 16 or later, while Cheerio's own docs say 22.19 or later. Check both against current docs and use a current LTS Node.

Sources:
- [Crawlee Quick Start](https://crawlee.dev/docs/quick-start)
- [Crawlee for JS](https://crawlee.dev/js)
- [Crawlee on GitHub](https://www.github.com/apify/crawlee)
- [Crawlee Review (Thunderbit)](https://thunderbit.com/blog/crawlee-review)
- [Crawlee Review: Quotes to Scrape (Thunderbit)](https://thunderbit.com/blog/crawlee)
- [Best JavaScript Web Scraping Libraries (ScrapingBee)](https://www.scrapingbee.com/blog/best-javascript-web-scraping-libraries/)
- [Best JavaScript Web Scraping Libraries in 2026 (Scrapfly)](https://scrapfly.io/blog/posts/best-javascript-web-scraping-libraries)
- [Best npm packages for web scraping 2026 (PkgPulse)](https://www.pkgpulse.com/guides/best-npm-packages-web-scraping-2026)
- [Web Scraping with Node.js in 2026 (DEV)](https://dev.to/vhub_systems_ed5641f65d59/web-scraping-with-nodejs-in-2026-axios-cheerio-playwright-crawlee-4f4g)