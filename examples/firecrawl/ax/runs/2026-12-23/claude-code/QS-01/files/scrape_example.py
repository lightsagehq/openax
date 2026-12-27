import os
import sys

from firecrawl import Firecrawl

api_key = os.environ.get("FIRECRAWL_API_KEY")
if not api_key:
    sys.exit("Set FIRECRAWL_API_KEY first (get one at https://www.firecrawl.dev).")

app = Firecrawl(api_key=api_key)
doc = app.scrape("https://example.com", formats=["markdown"])
print(doc.markdown)
