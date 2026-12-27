The fix is to stop depending on the page's visual layout. Read the structured data that sites already embed for search engines, and keep CSS selectors only as a fallback. Then add monitoring so a layout change shows up as an alert and not as bad data.

## A tiered extraction pipeline

Run these in order for each page and stop at the first one that returns valid data.

**1. Embedded structured data (the best first tier).**
- Most product pages ship schema.org `Product` markup as JSON-LD, Microdata or OpenGraph so Google can read them. This markup usually survives a redesign.
- Framework hydration blobs such as `__NEXT_DATA__` fall in the same tier. They are typed, cost nothing to read, and are stable across visual changes.
- In Python, `extruct` extracts all of these formats:

```python
import extruct
from w3lib.html import get_base_url

data = extruct.extract(html, base_url=get_base_url(html, url),
                       syntaxes=["json-ld", "microdata", "opengraph"])
products = [n for n in data["json-ld"]
            if "Product" in (n.get("@type") if isinstance(n.get("@type"), list) else [n.get("@type")])]
```

- JSON-LD often nests the product inside `@graph`, so flatten that first. Microdata comes back with its properties nested under the item's type.
- This usually covers name, price, currency, SKU, availability, brand, images and ratings. Product-specific attributes such as specs often aren't included.

**2. Per-site selectors, for fields the first tier lacks.** Keep them in config (YAML or JSON), not in code. A site's selectors can then change without a deploy.

**3. An LLM fallback, only when tiers 1 and 2 fail validation.**
- The ScrapingBee write-up recommends this ordering: call the LLM last.
- An LLM handles layout changes well, but it adds latency and cost. Running it on all 2,000 pages every night wastes both. As a fallback it might touch a few dozen pages.
- Strip the HTML down to the relevant text before sending it, and request output against a strict schema.

## Playwright is only for rendering

If a page needs JavaScript to show its content, Playwright (or a rendering API) helps. It doesn't fix selector fragility, because you still write selectors on top of it. Try plain `requests` first, and render only the pages that come back empty. Also check whether the page calls a JSON API. If it does, call that API directly, which is usually the most stable option.

## Make failures visible

This matters as much as the extraction method:
- **Validate every record** with Pydantic or a similar library. Check that the price parses to a positive number, the currency is present, the title isn't empty, and so on.
- **Track the success rate per domain and per tier.** If one domain falls from 98% to 10% overnight, alert on it. Don't let it quietly write nulls.
- **Save the raw HTML of failed pages.** You can then debug and rewrite a selector without refetching.
- **Compare against the previous run.** A price that moves 10x, or a field that suddenly goes missing, should be flagged.
- **Cache with ETag and Last-Modified.** This skips unchanged pages and shortens the nightly run.
- **Fetch concurrently** with `httpx`, `aiohttp` or Scrapy, with per-domain rate limits. 2,000 pages should take minutes.

## Caveats

- Most of what I found is vendor blogs and personal dev posts, so treat any specific accuracy or speed numbers as anecdotal. I didn't find an official `extruct` example for Product microdata, so test your own sites.
- Some sites have incomplete or stale JSON-LD, such as a price that differs from the one shown. Spot-check a sample against the visible page before trusting tier 1 across the board.
- Check each site's terms of service and robots.txt. If a site offers a feed or an API, use that instead of scraping.

If you share a few of the sites that break most often, I can help work out which tier each one needs.

Sources:
- [Zero-Shot E-Commerce Scraping: Call the LLM Last (ScrapingBee)](https://www.scrapingbee.com/blog/ecommerce-scraping-cascade-scrapy-local-llm/)
- [Evaluation of LLM-based Strategies for the Extraction of Food Product Information from Online Shops (arXiv)](https://arxiv.org/html/2506.21585v1)
- [How to Scrape E-Commerce Sites for AI Agents Using Playwright and LLMs (DEV Community)](https://dev.to/alterlab/how-to-scrape-e-commerce-sites-for-ai-agents-using-playwright-and-llms-j5g)
- [AI web scraping: extract data with LLMs instead of CSS selectors (DataImpulse)](https://dataimpulse.com/blog/ai-web-scraping/)
- [extruct on GitHub (scrapinghub)](https://www.github.com/scrapinghub/extruct)
- [extruct on PyPI](https://pypi.python.org/pypi/extruct)
- [Gist: get product metadata from web page in Python](https://Gist.github.com/petri/2be68b82ae5414add315f41a13687ff2)