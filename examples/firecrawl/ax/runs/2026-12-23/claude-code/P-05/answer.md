## Current package and client

- **Package:** `firecrawl`. The current docs say `pip install firecrawl`. The older name `firecrawl-py` is still on PyPI, and the quickstart still mentions it. The search results show `firecrawl` at 4.30.1, which is newer than the `firecrawl-py` pages (up to 4.24.0). I'd use `firecrawl` for new projects.
- **Client class:** `Firecrawl` (sync) and `AsyncFirecrawl` (async), both imported from `firecrawl`.
- **Legacy names:** Older tutorials use `FirecrawlApp` and `scrape_url`. That is the old v1 API. It's feature-frozen and, according to the PyPI pages, still available under `firecrawl.v1`.

## Scrape a URL

```bash
pip install firecrawl
export FIRECRAWL_API_KEY=fc-YOUR_API_KEY
```

```python
from firecrawl import Firecrawl

firecrawl = Firecrawl()  # reads FIRECRAWL_API_KEY; or Firecrawl(api_key="fc-...")

result = firecrawl.scrape("https://example.com", formats=["markdown", "html"])
print(result.markdown)
```

The default format is markdown. Response fields are snake_case, so `sourceURL` becomes `source_url`.

## Async

```python
import asyncio
from firecrawl import AsyncFirecrawl

async def main():
    client = AsyncFirecrawl()
    doc = await client.scrape("https://example.com", formats=["markdown"])
    print(doc.markdown)

asyncio.run(main())
```

## Caveats

- The docs say `scrape`, `search` and `interact` work without a key on a rate-limited tier. Other methods need a key.
- I didn't check the exact attribute access on the result (`result.markdown`). The docs example just prints the whole result. Check the returned object's type if you're using a different SDK version.
- The docs page and the quickstart disagree on the package name (`firecrawl` vs `firecrawl-py`). I'm going by the docs page and the newer PyPI releases.

Sources:
- [Firecrawl Python SDK docs](https://docs.firecrawl.dev/sdks/python)
- [Firecrawl Python quickstart](https://docs.firecrawl.dev/quickstarts/python.md)
- [PyPI: firecrawl](https://pypi.org/project/firecrawl)
- [PyPI: firecrawl 4.30.1](https://pypi.org/project/firecrawl/4.30.1/)
- [PyPI: firecrawl-py](https://pypi.org/project/firecrawl-py/)
- [PyPI: firecrawl-py 0.0.18 (legacy)](https://pypi.org/project/firecrawl-py/0.0.18)