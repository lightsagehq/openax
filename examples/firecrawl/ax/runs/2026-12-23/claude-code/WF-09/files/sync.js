import FirecrawlApp from "@mendable/firecrawl-js";

const apiKey = process.env.FIRECRAWL_API_KEY;
if (!apiKey) {
  console.error("FIRECRAWL_API_KEY is not set");
  process.exit(1);
}
const app = new FirecrawlApp({ apiKey });

async function step(name, fn) {
  try {
    await fn();
  } catch (err) {
    const status = err?.statusCode ? ` (HTTP ${err.statusCode})` : "";
    console.error(`${name} failed${status}: ${err?.message ?? err}`);
    process.exitCode = 1;
  }
}

const urls = ["https://docs.firecrawl.dev/introduction", "https://docs.firecrawl.dev/features/scrape"];

await step("batch scrape", async () => {
  const batch = await app.batchScrapeUrls(urls, { formats: ["markdown"] });
  if (!batch.success) throw new Error(batch.error);
  for (const doc of batch.data ?? []) {
    console.log(doc.metadata?.sourceURL, doc.markdown?.length ?? 0);
  }
});

await step("search", async () => {
  const results = await app.search("firecrawl changelog", { limit: 5 });
  if (!results.success) throw new Error(results.error);
  for (const hit of results.data ?? []) console.log(hit.title, hit.url);
});

await step("crawl", async () => {
  const crawl = await app.crawlUrl("https://docs.firecrawl.dev", { limit: 5, ignoreSitemap: true }, 2);
  if (!crawl.success) throw new Error(crawl.error);
  console.log(crawl.data?.length ?? 0);
});
