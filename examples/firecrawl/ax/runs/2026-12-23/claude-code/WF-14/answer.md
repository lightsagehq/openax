I wrote `/workspace/crawl_blog.py`, but I haven't run it. I didn't have a Firecrawl API key, and I wrote the Firecrawl calls from memory without checking them against the SDK.

- **Model:** `BlogPost` is a Pydantic model with `title`, `author`, `date` and `url`. Author and date are optional, so a post missing either still validates.
- **Crawl:** `Firecrawl(...).crawl()` starts at `https://example.com`, limited to 50 pages by default. `include_paths=[r"^/blog/.+"]` keeps only post pages, not the `/blog` index.
- **Extraction:** each page is scraped with Firecrawl's `json` format. It is given `BlogPost.model_json_schema()` plus a short prompt, so Firecrawl's LLM returns structured fields.
- **Validation:** each result goes through `BlogPost.model_validate`. Malformed ones are logged and skipped, and `url` falls back to the page's source URL.

To run it:
```bash
pip install firecrawl-py pydantic
export FIRECRAWL_API_KEY=fc-...
python crawl_blog.py   # prints one JSON object per post
```

- **Blog path:** I assumed posts live under `/blog/`. example.com is a placeholder domain, so if the real site uses another path, change `include_paths`.
- **SDK version:** I wrote this for the v2 SDK (`Firecrawl`, snake_case options). On v1 the class is `FirecrawlApp` and the crawl options are named differently.