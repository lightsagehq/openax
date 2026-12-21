# Fixes for each kind of problem

## Blocked for an agent but not a browser

The bot check treats the agent as a bot. Agents fetching docs are acting for a
developer, so let them through on docs paths.

- **Cloudflare:** in Security > Bots, allow verified bots, and add a WAF skip
  rule for docs paths whose User-Agent contains `Claude-User`, `ChatGPT-User`,
  `claude-code` or `curl`. If Bot Fight Mode is on, it can't be bypassed per
  path: turn it off for the docs host, or move docs to a host without it.
- **Vercel:** in Firewall, add a bypass rule for docs paths, or turn off Bot
  Protection's challenge for them.
- **Other bot checks (DataDome, PerimeterX, Imperva, AWS WAF):** add an allow
  rule for docs paths and the user agents above.
- **Login redirect:** public docs pages shouldn't need a login. Move gated
  content to its own paths so the rest stays public.

## Blocked for every profile

The site blocks requests that don't look like a full browser connection.
Agents are blocked too. Ask whoever owns the CDN to exempt docs paths, or
serve docs from a host without the check.

## Empty without JavaScript

The page builds its text in the browser. Agents that don't run JavaScript get
an empty shell.

- Turn on server-side rendering or static generation for docs pages
  (Next.js, Docusaurus, Astro, Mintlify and similar do this by default).
- At minimum, serve a Markdown version (`<page>.md` or `Accept:
  text/markdown`) and link it from the HTML and llms.txt.

## No Markdown version

- Serve `<page>.md` for each docs page, and answer `Accept: text/markdown`
  with Markdown. Most docs platforms (Mintlify, Fern, ReadMe, GitBook) have a
  setting; Docusaurus has plugins.
- Link the Markdown pages from llms.txt. Agents make far fewer 404s when they
  can find Markdown pages from llms.txt.

## llms.txt missing or broken

- Add `/llms.txt` with an H1 (the product), a one-line summary, and sections
  of links to Markdown pages: quickstart, auth, errors, API reference, SDKs.
- Fix or remove links that don't resolve. A broken link in llms.txt sends
  agents straight to a 404.
- Step 8 drafts one from the docs (see `templates.md`).

## robots.txt disallows agents

`Claude-User` and `ChatGPT-User` fetch pages because a person asked. If
robots.txt disallows them on docs paths, remove that rule. Keep training-crawler
rules (`GPTBot`, `ClaudeBot`) separate; they are a different decision.

## Guessed paths return 404

Agents guess common paths before they look for the real one. Add a redirect
from each guessed path to the page it should reach (`/docs/getting-started` to
`/docs/quickstart`, `/docs/authentication` to your auth page). A redirect is
cheap and turns a dead end into the right page. Don't create thin pages just
to answer a guess.
