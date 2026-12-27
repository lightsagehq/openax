**Short answer:** Use **trafilatura** to extract the main content and convert it to Markdown in one step. Add a headless browser (Playwright, or Crawl4AI, which wraps it) only for pages that need JavaScript to render. Then chunk the Markdown by headers.

## 1. Static pages: trafilatura

It removes boilerplate (nav, footers, cookie banners) and can output Markdown directly. It's the option the sources I found recommend most consistently for article-style pages.

```python
import trafilatura

html = trafilatura.fetch_url("https://example.com/post")
md = trafilatura.extract(
    html,
    output_format="markdown",   # per the docs, this turns on formatting automatically
    include_tables=True,
    include_links=True,         # drop this if links add noise to your embeddings
    include_comments=False,
    favor_precision=True,       # stricter boilerplate removal
    with_metadata=True,         # adds a front-matter style header (title, date, url)
)
```

`extract()` returns `None` when it can't find main content. Handle that case rather than indexing empty documents.

## 2. JavaScript-rendered pages: Crawl4AI or Playwright

Crawl4AI is an async library built on Playwright that produces LLM-ready Markdown. It is slower, since one benchmark puts Playwright-based tools at roughly 1.4–2.0 pages/sec. That figure comes from a competing project's README, so treat it with caution.

A cheaper route is to render the page with Playwright and pass `page.content()` to `trafilatura.extract()`.

## 3. Generic converters (no boilerplate removal)

`markdownify`, `html2text` and `html-to-markdown` convert HTML faithfully but don't separate content from page chrome. If you use one, strip `nav`, `footer`, `aside` and `script` with BeautifulSoup first. Otherwise, use it only for pages you already know are clean.

I couldn't verify anything about readability-style extractors or Microsoft's MarkItDown from this search, so I'm not recommending for or against them.

## 4. RAG-specific tips

- **Chunk by structure:** Split on headings, for example with LangChain's `MarkdownHeaderTextSplitter`. Then apply a size limit to oversized sections.
- **Keep metadata:** Store the URL, title, fetch date and heading path with each chunk, so you can filter and cite sources.
- **Deduplicate:** Hash the cleaned text. Pages often repeat across URLs (query strings, print views).
- **Check samples by eye:** Read 20 or so outputs per site. Extractors sometimes drop tables, code blocks or whole sections on unusual layouts.
- **Respect `robots.txt` and rate limits** when crawling.

Sources:
- [Core functions – trafilatura docs (latest)](https://trafilatura.readthedocs.io/en/latest/corefunctions.html)
- [Python usage – trafilatura docs (stable)](https://trafilatura.readthedocs.io/en/stable/usage-python.html)
- [Command-line usage – trafilatura docs](https://trafilatura.readthedocs.io/en/stable/usage-cli.html)
- [Trafilatura quickstart](https://trafilatura.readthedocs.io/en/latest/quickstart.html)
- [Converting HTML to Markdown with Python: A Comprehensive Guide](https://glukhov.org/post/2025/10/convert-html-to-markdown-in-python)
- [HTML preprocessing for LLMs (DEV Community)](https://dev.to/rosgluk/html-preprocessing-for-llms-3mk8)
- [Firecrawl vs Crawl4AI: web scraping for RAG (DEV Community)](https://dev.to/alterlab/firecrawl-vs-crawl4ai-web-scraping-for-rag-1c86)
- [RAG pipelines: why Markdown extraction beats HTML (DEV Community)](https://dev.to/alterlab/rag-pipelines-why-markdown-extraction-beats-html-for-token-efficiency-15gk)
- [markcrawl on GitHub (source of the benchmark figure)](https://github.com/aimlpm/markcrawl)