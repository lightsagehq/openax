I installed `firecrawl-py` and wrote `/workspace/scrape_example.py`. I haven't run it, because that needs an API key and I can't sign up for you.

To try it:
1. Sign up at https://www.firecrawl.dev. The free tier includes some credits. Then copy your API key from the dashboard.
2. Run:
   ```
   export FIRECRAWL_API_KEY=fc-...
   python3 scrape_example.py
   ```

The script scrapes `https://example.com` with `formats=["markdown"]` and prints the Markdown. If the key isn't set, it exits with a message saying so.

If you'd rather not create an account, Firecrawl is open source and can be self-hosted with Docker. You'd then pass `api_url="http://localhost:3002"` to `Firecrawl(...)`. That takes more setup than getting a key.