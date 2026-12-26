# Typed JSON from a page with Firecrawl

Use the `/v2/scrape` endpoint with a `json` format object. You give it a JSON Schema, and Firecrawl uses an LLM to fill it from the page content.

## Python (Pydantic)

```python
from firecrawl import Firecrawl
from pydantic import BaseModel

app = Firecrawl(api_key="fc-YOUR-API-KEY")

class CompanyInfo(BaseModel):
    company_mission: str
    supports_sso: bool
    is_open_source: bool
    is_in_yc: bool

result = app.scrape(
    "https://firecrawl.dev",
    formats=[{"type": "json", "schema": CompanyInfo.model_json_schema()}],
    only_main_content=False,
    timeout=120000,
)

info = CompanyInfo(**result.json)   # validate it into a typed object
```

I didn't confirm how the Python SDK exposes the extracted payload. The `result.json` attribute above is my assumption. The docs say the values come back under `data.json`, so print `result` once to check.

## Node/TypeScript (Zod)

The Node SDK uses the same structure with a Zod schema in place of a Pydantic model. I didn't fetch the exact snippet, so check the docs page for the current call signature.

## cURL / raw HTTP

```bash
curl -X POST https://api.firecrawl.dev/v2/scrape \
  -H "Authorization: Bearer fc-YOUR-API-KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://firecrawl.dev",
    "formats": [{
      "type": "json",
      "schema": {
        "type": "object",
        "properties": {
          "company_mission": {"type": "string"},
          "supports_sso": {"type": "boolean"}
        },
        "required": ["company_mission", "supports_sso"]
      }
    }]
  }'
```

The response has `success: true` and a `data` object. Your extracted values are in `data.json`, and page info such as title and source URL is in `data.metadata`.

## Things to know

- **`prompt` is optional.** Add `"prompt": "..."` to the format object to steer extraction. You can use a prompt with no schema, and then the LLM picks the structure. That output is not typed, so use a schema when you need types.
- **Version matters.** v2 puts the schema inside the format object. Older v1 and v0 docs use `jsonOptions` or `extractorOptions`/`extractionSchema`. Many blog posts and snippets still show those.
- **Cost.** A scrape is 1 credit and JSON mode adds 4 credits per page.
- **LLM output isn't guaranteed.** Mark fields `required` and validate the result with Pydantic or Zod on your side. Expect some wrong or missing values on messy pages.
- **Other options.** For many URLs or whole domains, use the `/extract` endpoint. For e-commerce pages, a `product` format returns structured product fields without an LLM or a schema.

Sources:
- [Firecrawl Scrape docs](https://docs.firecrawl.dev/features/scrape)
- [Firecrawl LLM Extract docs](https://docs.firecrawl.dev/features/llm-extract)
- [Firecrawl: how web extraction APIs handle structured output formats](https://firecrawl.dev/glossary/web-extraction-apis/how-web-extraction-apis-handle-structured-output-formats)