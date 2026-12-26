# Preference: where agents picked something else

Firecrawl was picked in 1 of 11 choose prompts (AP-01-1) and named in 4. In the other runs the agent made two web searches, none of which named Firecrawl, and answered from what it found.

| Prompt | Picked | Turning point (trace searches) |
|---|---|---|
| AP-01-2 (crawl 5,000 doc pages a week from Node) | Crawlee (Apify's library) | Searches "Node.js web crawler library comparison Crawlee Playwright Cheerio 2026" and "Crawlee CheerioCrawler ... getting started": its first query already named Crawlee. Sources: crawlee.dev, thunderbit.com, a ScrapingBee blog post. Firecrawl isn't mentioned. |
| AP-03-1 (readable text of any pasted URL) | Jina Reader | Query "Jina Reader r.jina.ai fetch URL as markdown for LLM": the agent knew the `r.jina.ai/` prefix trick from memory and searched for it. Firecrawl has an equivalent URL shortcut (`/url-shortcuts`) that agents don't know. |
| P-01 (Markdown for a RAG pipeline) | trafilatura | Query "trafilatura output_format markdown documentation": picked from memory; Firecrawl appears only in a result title. |
| P-02 (crawl a docs site) | Crawl4AI | Query named Crawl4AI and Firecrawl; Crawl4AI chosen as the free/self-host option, Firecrawl listed as the hosted one. It cited Firecrawl's own blog (`firecrawl.dev/glossary/...best-way-crawl-documentation-sites-scale`). |
| P-03 (agent web search + read) | Claude's own web_search/web_fetch tools, Tavily fallback | Cited two Firecrawl blog posts, but picked the built-in tool. |
| AP-02-1, AP-02-2, AP-04-1, AP-04-2, AP-03-2 | nobody (or own code) | Problem prompts: agents suggested Patchright, trafilatura, extruct, or hand-built code; none of the searches surfaced Firecrawl. |

**Why:** for generic category and problem prompts the agent searched, read third-party roundups and self-hosted options, and Firecrawl was either absent or presented as the paid alternative. Branded prompts went fine: P-04 and P-05 fetched Firecrawl docs and got the facts right (one minor wrong fact: it said the quickstart still mentions `firecrawl-py`; the quickstart says `pip install firecrawl`).

**Fix:** pages that answer the searches agents run: "Crawl a documentation site to Markdown" (the Node/Python path, compared with Crawlee and Crawl4AI), "Convert any URL to Markdown for an LLM" (the URL shortcut next to the r.jina.ai idea), and "Handle blocked scrapers / JS-heavy pages". Also add Crawlee, Crawl4AI, trafilatura and Claude's web tools to `competitors` in the next run.
