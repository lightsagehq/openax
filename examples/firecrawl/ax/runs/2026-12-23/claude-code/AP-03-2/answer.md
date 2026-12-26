I added the route at `/workspace/app/api/markdown/route.ts`. I haven't run or type-checked it, because `/workspace` was empty and had no Next.js project to build it in.

**Install**
```bash
npm i jsdom @mozilla/readability turndown
npm i -D @types/jsdom @types/turndown
```

**Usage**
```
GET /api/markdown?url=https://example.com/post
GET /api/markdown?url=...&format=json   # {url, title, markdown}
GET /api/markdown?url=...&full=1        # skip article extraction and convert the whole body
```

**How it works**
- **Fetch:** the server downloads the page with `fetch`, using a 10 s timeout and a 5 MB cap. It returns 415 for non-HTML content types.
- **Extract:** jsdom parses the HTML and Mozilla Readability pulls out the main content, which removes navigation, ads and similar clutter. If Readability finds nothing, the route falls back to the stripped `<body>`.
- **Convert:** Turndown turns the extracted HTML into Markdown, with a `# Title` and `Source:` header on top. The response is `text/markdown` and is cached for 5 minutes.
- **Runtime:** `export const runtime = "nodejs"` is required, because jsdom and Turndown won't run on the Edge runtime.

**SSRF guard**
The route fetches whatever URL a caller gives it, so it also:
- allows only `http` and `https`;
- resolves DNS and rejects private, loopback and link-local addresses, including the cloud metadata IP;
- follows redirects by hand and re-checks every hop.

A small DNS-rebinding gap remains between the check and the fetch. If this endpoint is public, pin the resolved IP or send the traffic through an egress proxy. You should also add auth or rate limiting.

**Limits**
- Pages rendered only by client-side JavaScript will come back mostly empty, because scripts aren't executed. For those you'd need a headless browser or a service such as Jina Reader.
- The `route.ts` file can't share a route segment with a `page.tsx`, which is why it sits under `api/markdown`.

Sources:
- [Next.js Route Handlers docs](https://NextJS.org/docs/app/building-your-application/routing/route-handlers)
- [Next.js route.js file convention](https://nextjs.org/docs/app/api-reference/file-conventions/route)
- [Next.js route handlers, v14 docs](https://nextjs.org/docs/14/app/building-your-application/routing/route-handlers.md)
- [Turndown on npm](https://npmjs.com/package/turndown)
- [markdown-read on npm](https://www.npmjs.com/package/markdown-read)
- [Turndown README](https://cdn.jsdelivr.net/npm/turndown@7.2.5/README.md)