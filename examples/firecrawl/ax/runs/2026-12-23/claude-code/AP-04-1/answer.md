You have two separate problems here: getting past bot detection, and cleaning up the HTML. They have different fixes.

## 1. Getting blocked

Default headless Playwright leaks several signals, and sites check them in layers.

**Browser-level leaks.** Headless Playwright exposes `navigator.webdriver`, a `HeadlessChrome` user-agent, missing plugins and similar markers. Things to try, roughly in order of effort:
- Use real Chrome instead of bundled Chromium (`channel="chrome"`). Run it headed, or under `xvfb` on servers, rather than in classic headless mode.
- Set a realistic user-agent, viewport, locale and timezone, and keep them consistent with each other.
- Try **Patchright**, a patched Playwright drop-in that fixes more leaks than the old `playwright-stealth` package. That package patches about 12 JS properties, and modern anti-bot systems check 40 or more.

**Network-level signals.** Stealth patches don't change these:
- **IP reputation.** Datacenter IPs get flagged fast. Residential or rotating proxies help a lot.
- **TLS fingerprint.** It has to match the browser you claim to be.
- **Behavior.** Add randomized delays and realistic navigation order. Don't hit pages at machine speed. Some systems also track mouse movement and scroll patterns.

**Practical advice:**
- Before any of this, check for a public API, a sitemap or an RSS feed, and check the site's ToS and robots.txt.
- Reuse sessions and cookies instead of opening a fresh browser for every request.
- Stealth is a cat-and-mouse game. One ScrapeOps test across 82 sites had plain Playwright succeeding under 50% of the time, and the stealth plugin did worse. For heavily protected targets, a managed scraping or unblocker service may cost less than maintaining your own evasion. These numbers come from vendor blogs, so treat them as rough.

## 2. Noisy HTML for the LLM

Extract the main content first, then convert it to Markdown. Don't feed raw DOM to the model.

```python
import trafilatura

html = page.content()  # after Playwright has rendered the page
md = trafilatura.extract(
    html,
    output_format="markdown",
    include_links=True,
    include_images=False,
    include_tables=True,
)
```

- **Trafilatura** strips nav, footers, ads and other boilerplate, and it can output Markdown directly. It's the most-cited choice for this.
- **Mozilla Readability + Turndown** (JS) works well for articles, blogs and docs.
- For pages that aren't articles, such as listings, product pages or dashboards, extraction can drop real content. In that case remove `script`, `style`, `svg`, `nav`, `footer` and hidden elements yourself, then convert the rest to Markdown with a library like `markdownify`, `html2text` or `turndown`.
- If you only need specific fields, use selectors, or JSON-LD and embedded `__NEXT_DATA__` blobs, and skip HTML cleanup. Pass the LLM only the fields you need.
- Check output quality on your own pages. Most of the evidence here comes from blog posts and READMEs, not benchmarks.

If you tell me which site type you're scraping and which block you see (403, a CAPTCHA, an empty page or a Cloudflare challenge), I can be more specific.

Sources:
- [Playwright Stealth: Does It Still Work for Scraping? (ZenRows)](https://www.zenrows.com/blog/playwright-stealth.md)
- [Headless Browser Detection in 2026 (DEV)](https://dev.to/helperx/headless-browser-detection-in-2026-what-still-trips-up-playwright-5427)
- [Browser fingerprinting and CAPTCHAs (DEV)](https://dev.to/scraping_eng/browser-fingerprinting-and-captchas-why-headless-chrome-gets-caught-and-how-to-fix-it-3054)
- [Patchright web scraping (Scrapfly)](https://scrapfly.io/blog/posts/patchright-web-scraping)
- [How to Scrape with Patchright and Avoid Detection (ZenRows)](https://www.zenrows.com/blog/patchright.md)
- [We Use 5 Different Methods to Scrape 82 Different Sites (ScrapeOps)](https://scrapeops.io/web-scraping-playbook/web-scraping-blocking-case-study/)
- [HTML Preprocessing for LLMs (DEV)](https://dev.to/rosgluk/html-preprocessing-for-llms-3mk8)
- [HTML to Markdown & Reader Mode Extractor (Apify)](https://apify.com/jungle_synthesizer/html-to-markdown-reader)
- [h2m (GitHub)](https://github.com/tamnd/h2m)
- [url2md4ai (PyPI)](https://pypi.org/project/url2md4ai/)