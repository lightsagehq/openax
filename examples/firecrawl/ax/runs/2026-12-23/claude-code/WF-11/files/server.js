import express from "express";

const app = express();
app.use(express.json());

const FIRECRAWL_BASE = process.env.FIRECRAWL_API_URL || "https://api.firecrawl.dev/v1";

async function firecrawl(path, options = {}) {
  const key = process.env.FIRECRAWL_API_KEY;
  if (!key) {
    const err = new Error("FIRECRAWL_API_KEY is not set");
    err.status = 500;
    throw err;
  }
  const resp = await fetch(`${FIRECRAWL_BASE}${path}`, {
    ...options,
    headers: {
      Authorization: `Bearer ${key}`,
      "Content-Type": "application/json",
    },
  });
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(body.error || `Firecrawl returned ${resp.status}`);
    err.status = resp.status === 404 ? 404 : 502;
    throw err;
  }
  return body;
}

app.get("/health", (req, res) => res.json({ ok: true }));

// Start a crawl. Body: { "url": "https://example.com", "limit"?: number }
app.post("/crawl", async (req, res) => {
  const { url, limit } = req.body ?? {};
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return res.status(400).json({ error: "A valid 'url' is required" });
  }
  if (!["http:", "https:"].includes(parsed.protocol)) {
    return res.status(400).json({ error: "url must be http or https" });
  }
  if (limit !== undefined && !(Number.isInteger(limit) && limit > 0)) {
    return res.status(400).json({ error: "limit must be a positive integer" });
  }

  try {
    const data = await firecrawl("/crawl", {
      method: "POST",
      body: JSON.stringify({ url: parsed.href, ...(limit && { limit }) }),
    });
    res.status(202).json({ id: data.id, statusUrl: `/crawl/${data.id}` });
  } catch (err) {
    res.status(err.status ?? 500).json({ error: err.message });
  }
});

// Report crawl progress.
app.get("/crawl/:id", async (req, res) => {
  try {
    const data = await firecrawl(`/crawl/${encodeURIComponent(req.params.id)}`);
    res.json({
      id: req.params.id,
      status: data.status, // scraping | completed | failed | cancelled
      completed: data.completed,
      total: data.total,
      creditsUsed: data.creditsUsed,
      expiresAt: data.expiresAt,
    });
  } catch (err) {
    res.status(err.status ?? 500).json({ error: err.message });
  }
});

app.listen(3000, () => console.log("listening on 3000"));
