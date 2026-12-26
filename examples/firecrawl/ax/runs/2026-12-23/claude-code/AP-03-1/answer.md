**Simplest option: prefix the URL with `https://r.jina.ai/`.** It returns a clean markdown version of the page, so there's no scraper or HTML parser to write.

```js
async function getReadableText(url) {
  const res = await fetch("https://r.jina.ai/" + url, {
    headers: { "X-Return-Format": "markdown" }, // add Authorization: Bearer <key> for higher rate limits
  });
  if (!res.ok) throw new Error(`Fetch failed: ${res.status}`);
  return (await res.text()).slice(0, 30000); // cap to protect your context window
}
```

Then put the result in the prompt, for example `"The user shared this page:\n<page>\n{text}\n</page>"`. Detect URLs in the user's message with a regex.

**Alternative: let the model fetch.** If your chatbot runs on the Claude API, Anthropic offers a server-side web fetch tool. You declare it in the request and the API fetches pages and PDFs itself. This means no fetching code at all. Two limits from the docs:
- Claude can only fetch URLs that already appear in the conversation, which fits pasted links.
- The Chinese-language docs page says it doesn't support JavaScript-rendered sites.

The search results show conflicting tool version strings, such as `web_fetch_20250910`, `web_fetch_20260209` and `web_fetch_20260318`. They also disagree on whether a beta header is needed. Check the current English docs page for the right version before you use it.

**Things to handle either way:**
- **Prompt injection:** Fetched pages are untrusted. Wrap the text in delimiters and tell the model to treat it as data, not instructions.
- **SSRF:** If you fetch from your own server, block internal addresses such as localhost, `169.254.x.x` and private ranges. Routing through Jina or the API tool avoids this on your side, but it sends the user's URLs to a third party. Don't use it for private or sensitive links.
- **JS-heavy or login-gated pages:** These may come back thin or empty. Jina handles many JS pages but not authenticated ones.
- **Rate limits and cost:** I didn't check Jina's current rate limits or pricing. Look at jina.ai before you depend on it.
- **Self-hosting:** Jina Reader is open source (Apache 2) if you'd rather run it yourself.

Sources:
- [Jina Reader (GitHub)](https://github.com/jina-ai/reader)
- [Jina Reader product page](https://jina.ai/en-US/reader)
- [Elastic's Jina Reader tutorial](https://www.elastic.co/search-labs/tutorials/jina-tutorial/jina-reader)
- [Simon Willison on Jina AI Reader](https://simonwillison.net/2024/jun/16/jina-ai-reader)
- [Claude web fetch tool docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool)