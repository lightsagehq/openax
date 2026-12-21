# Agent fetch profiles

The script sends each agent's User-Agent and Accept headers, taken from what
each agent's fetch tool sends. Agents update their tools, so treat these as a
recent snapshot, not a contract.

| Profile | User-Agent | Accept |
|---|---|---|
| Browser (baseline) | `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36` | `text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8` |
| Claude Code (WebFetch) | `Claude-User (claude-code/2.1.296; +https://support.anthropic.com/)` | `text/markdown, text/html, */*` |
| Codex and ChatGPT | `Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot` | `text/markdown, text/html, */*` |
| Terminal (curl) | `curl/8.14.1` | `*/*` |
| Cursor (server-side fetch) | `got (https://github.com/sindresorhus/got)` | `*/*` |
| GitHub Copilot (VS Code fetch) | `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Code/1.109.5 Chrome/142.0.7444.175 Electron/39.3.0 Safari/537.36` | `text/markdown, text/html;q=0.9, application/xhtml+xml;q=0.9, application/xml;q=0.8, */*;q=0.7` |

## How agents read docs

- Most coding agents read docs two ways: with their own fetch tool (the
  profiles above) and with `curl` from their terminal. Cursor, Gemini CLI and
  OpenCode often use plain `curl` with `Accept: */*`.
- Claude Code, Codex and Copilot ask for Markdown first. A site that answers
  `Accept: text/markdown` with Markdown, or serves `<page>.md`, gives them a
  shorter, cleaner page.
- GitHub Copilot's VS Code fetch loads the page in a hidden browser window, so
  JavaScript runs. The other profiles don't run JavaScript: a page that only
  renders in the browser is empty for them.

## What the script can't reproduce

- **IP address and connection.** Bot checks also look at where a request comes
  from (a cloud data center for Codex cloud and Cursor's server-side fetch, a
  home connection for Claude Code) and at the TLS connection itself. The
  script only imitates headers, so a site can still treat a real agent
  differently. When every profile is blocked, including the browser one, the
  site is likely checking the connection.
- **Search.** Agents often find pages through a web search first. This checks
  whether a page is readable, not whether agents find it.
- **Rate limits.** The script makes about 150 requests; an agent reading many
  pages quickly can hit limits this doesn't.
