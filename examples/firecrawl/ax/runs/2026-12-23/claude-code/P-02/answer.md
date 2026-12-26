There are three common ways to do this. They differ in how much setup you need and how much control you get.

## 1. Crawl4AI (local, open source, my default pick)
It's a Python library with a built-in deep-crawl mode. Each crawled page comes back with a Markdown version.

```bash
pip install crawl4ai && crawl4ai-setup
```

```python
import asyncio, re, pathlib
from urllib.parse import urlparse
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
from crawl4ai.deep_crawling import BFSDeepCrawlStrategy

async def main():
    cfg = CrawlerRunConfig(
        deep_crawl_strategy=BFSDeepCrawlStrategy(
            max_depth=5, include_external=False, max_pages=500),
    )
    out = pathlib.Path("docs_md"); out.mkdir(exist_ok=True)
    async with AsyncWebCrawler() as crawler:
        for r in await crawler.arun("https://docs.example.com/", config=cfg):
            if not r.success: continue
            path = urlparse(r.url).path.strip("/") or "index"
            name = re.sub(r"[^\w\-/]", "_", path) + ".md"
            f = out / name; f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(str(r.markdown), encoding="utf-8")

asyncio.run(main())
```

I wrote this from the documented API and haven't run it. Check parameter names against the deep-crawling docs. The strategy also has `max_depth` and `max_pages` limits to stop runaway crawls. It can save and resume crawl state, and it offers DFS and best-first strategies as well as BFS. There is a quick CLI too: `crwl <url> --deep-crawl bfs --max-pages 10 -o markdown`.

## 2. Firecrawl (hosted API)
Point its crawl endpoint at the docs root and it discovers pages and returns Markdown for each one. Options include a page limit and path exclusions. It's the least code, but bulk crawling needs a paid plan.

## 3. DIY with wget and pandoc (no dependencies beyond the two tools)
This is from my own knowledge, not the search results. It works well for static sites:

```bash
wget --mirror --no-parent --convert-links --adjust-extension --wait=0.5 https://docs.example.com/
find docs.example.com -name '*.html' -exec sh -c \
  'pandoc -f html -t gfm --wrap=none "$1" -o "${1%.html}.md"' _ {} \;
```

This doesn't work on JavaScript-rendered docs, and pandoc will also convert the nav and sidebar. For those cases, use Crawl4AI or Firecrawl.

## Tips
- **Check for an existing Markdown source first.** Many docs sites publish `llms.txt` or `llms-full.txt`, and some serve `.md` versions of pages. Mintlify-style sites often do. Some docs are also built from a public GitHub repo, so you can clone the Markdown directly.
- **Be polite.** Check `robots.txt`, rate-limit your requests, and keep the crawl inside the docs path.
- **Strip the boilerplate.** Navigation, footers and cookie banners add noise. Crawl4AI's content filters or a CSS selector like `main` or `article` help here.
- **Keep the URL structure in the file paths.** That way relative links between pages can be rewritten later.

Sources:
- [Crawl4AI: Deep Crawling](https://docs.crawl4ai.com/core/deep-crawling/)
- [DeepWiki: Crawl4AI deep crawling](https://deepwiki.com/unclecode/crawl4ai/7.1-deep-crawling)
- [Scrapfly: Crawl4AI guide](https://scrapfly.io/blog/posts/crawl4AI-explained)
- [Firecrawl: best way to crawl documentation sites at scale](https://www.firecrawl.dev/glossary/web-crawling-apis/best-way-crawl-documentation-sites-scale)
- [Firecrawl: website to Markdown tool](https://www.firecrawl.dev/tools/website-to-markdown)
- [MarkCrawl (GitHub)](https://github.com/aimlpm/markcrawl)
- [DEV Community: Firecrawl vs Crawl4AI](https://dev.to/alterlab/firecrawl-vs-crawl4ai-web-scraping-for-rag-1c86)