#!/usr/bin/env python3
"""Fetch a docs site the way coding agents do and report what each one gets.

Each agent profile sends the User-Agent and Accept headers that agent sends
when it reads a page. For a sample of docs pages the script records, per
profile: the status, whether a bot check or login blocked it, whether the page
has any text without JavaScript, and whether a Markdown version came back. It
also checks llms.txt, AGENTS.md, robots.txt rules for agents, Markdown copies
of pages (`<page>.md`) and paths agents often guess. llms.txt and AGENTS.md are
looked for on the product's main domain too (`--domain`), since many products
publish them there rather than on the docs site.

Requests to one host are spaced out (`--delay`), and a 429 is retried after the
wait the server asks for. Anything still rate limited is reported as not
checked, never as blocked or missing.

Usage:

    python3 agent_fetch_check.py https://example.com/docs --domain example.com \
        --pages 15 --out ax/site-check.json
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import gzip
import json
import re
import sys
import threading
import time
import zlib
from html.parser import HTMLParser
from typing import Any, Iterable, Optional
from urllib import error, parse, request, robotparser

TIMEOUT = 20
MAX_BYTES = 3_000_000
WORKERS = 6
DELAY = 0.25  # seconds between requests to one host; --delay changes it
RETRIES = 2  # extra tries for a 429
MAX_RETRY_WAIT = 30
JS_ONLY_WORDS = 80  # fewer visible words than this in HTML counts as empty

# Header profiles. Sources: User-Agent and Accept headers observed from each
# agent's fetch tool. Headers are all this reproduces: an agent's IP address
# and TLS fingerprint can still be treated differently by a bot check.
PROFILES: list[dict[str, Any]] = [
    {
        "id": "browser",
        "label": "Browser (baseline)",
        "agents": "a person in Chrome",
        "ua": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
        ),
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "renders_js": True,
    },
    {
        "id": "claude-code",
        "label": "Claude Code (WebFetch)",
        "agents": "Claude Code",
        "ua": "Claude-User (claude-code/2.1.296; +https://support.anthropic.com/)",
        "accept": "text/markdown, text/html, */*",
        "renders_js": False,
    },
    {
        "id": "chatgpt-user",
        "label": "Codex and ChatGPT (ChatGPT-User)",
        "agents": "Codex, ChatGPT",
        "ua": (
            "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; "
            "ChatGPT-User/1.0; +https://openai.com/bot"
        ),
        "accept": "text/markdown, text/html, */*",
        "renders_js": False,
    },
    {
        "id": "curl",
        "label": "Terminal (curl)",
        "agents": "Cursor, Gemini CLI, OpenCode, and any agent reading docs from its shell",
        "ua": "curl/8.14.1",
        "accept": "*/*",
        "renders_js": False,
    },
    {
        "id": "cursor-fetch",
        "label": "Cursor (server-side fetch)",
        "agents": "Cursor",
        "ua": "got (https://github.com/sindresorhus/got)",
        "accept": "*/*",
        "renders_js": False,
    },
    {
        "id": "vscode",
        "label": "GitHub Copilot (VS Code fetch)",
        "agents": "GitHub Copilot in VS Code",
        "ua": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Code/1.109.5 Chrome/142.0.7444.175 "
            "Electron/39.3.0 Safari/537.36"
        ),
        "accept": (
            "text/markdown, text/html;q=0.9, application/xhtml+xml;q=0.9, "
            "application/xml;q=0.8, */*;q=0.7"
        ),
        # VS Code loads the page in a hidden browser window, so JavaScript runs.
        "renders_js": True,
    },
]
PROFILE_BY_ID = {p["id"]: p for p in PROFILES}

# Paths agents often try on a docs site whether or not they exist.
GUESSED_PATHS = [
    "llms.txt",
    "llms-full.txt",
    "quickstart",
    "getting-started",
    "installation",
    "authentication",
    "errors",
    "api-reference",
    "reference",
    "sdks",
    "changelog",
]
ORIGIN_GUESSES = ["llms.txt", "llms-full.txt", "openapi.json", "openapi.yaml"]

PRIORITY_WORDS = [
    "quickstart",
    "quick-start",
    "getting-started",
    "get-started",
    "install",
    "auth",
    "api-key",
    "error",
    "sdk",
    "reference",
]

BLOCK_STATUSES = {401, 403, 407, 451, 503}
CHALLENGE_MARKERS = [
    ("cf-chl", "Cloudflare challenge"),
    ("challenge-platform", "Cloudflare challenge"),
    ("just a moment...", "Cloudflare challenge"),
    ("attention required! | cloudflare", "Cloudflare block"),
    ("cf-browser-verification", "Cloudflare challenge"),
    ("_incapsula_resource", "Imperva bot check"),
    ("px-captcha", "PerimeterX bot check"),
    ("captcha-delivery.com", "DataDome bot check"),
    ("vercel security checkpoint", "Vercel bot check"),
    ("awswaf", "AWS WAF challenge"),
    ("checking your browser", "bot check"),
    ("enable javascript and cookies to continue", "bot check"),
]
LOGIN_PATH = re.compile(r"/(login|log-in|signin|sign-in|sso|auth/login|oauth)(/|$|\?)", re.I)


# --------------------------------------------------------------------------
# HTTP


class _Response:
    def __init__(
        self,
        url: str,
        status: Optional[int],
        final_url: str,
        content_type: str,
        body: str,
        error_text: Optional[str] = None,
    ) -> None:
        self.url = url
        self.status = status
        self.final_url = final_url
        self.content_type = content_type
        self.body = body
        self.error = error_text


def _decode(raw: bytes, encoding: str, content_type: str) -> str:
    encoding = (encoding or "").lower()
    try:
        if encoding == "gzip":
            raw = gzip.decompress(raw)
        elif encoding == "deflate":
            raw = zlib.decompress(raw)
    except Exception:
        pass
    charset = "utf-8"
    match = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    if match:
        charset = match.group(1)
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


_turns_lock = threading.Lock()
_next_turn: dict[str, float] = {}
_rate_limited_lock = threading.Lock()
RATE_LIMITED: list[str] = []


def _wait_turn(url: str) -> None:
    """Space requests to one host DELAY seconds apart, across threads."""
    if DELAY <= 0:
        return
    host = parse.urlparse(url).netloc.lower()
    with _turns_lock:
        now = time.monotonic()
        at = max(now, _next_turn.get(host, 0.0))
        _next_turn[host] = at + DELAY
    if at > now:
        time.sleep(at - now)


def _retry_wait(resp_headers: Any, attempt: int) -> float:
    value = (resp_headers.get("Retry-After", "") if resp_headers else "") or ""
    try:
        return min(max(float(value.strip()), 0.0), MAX_RETRY_WAIT)
    except ValueError:
        return min(5.0 * attempt, MAX_RETRY_WAIT)


def fetch(url: str, profile: dict[str, Any]) -> _Response:
    """GET the URL as the profile would. A 429 is retried; one that stays 429 is recorded."""
    for attempt in range(1, RETRIES + 2):
        resp, headers = _fetch_once(url, profile)
        if resp.status != 429:
            return resp
        if attempt <= RETRIES:
            time.sleep(_retry_wait(headers, attempt))
    with _rate_limited_lock:
        RATE_LIMITED.append(url)
    return resp


def _fetch_once(url: str, profile: dict[str, Any]) -> tuple[_Response, Any]:
    _wait_turn(url)
    headers = {"User-Agent": profile["ua"], "Accept": profile["accept"]}
    req = request.Request(url, headers=headers, method="GET")
    try:
        with request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read(MAX_BYTES)
            ctype = resp.headers.get("Content-Type", "")
            body = _decode(raw, resp.headers.get("Content-Encoding", ""), ctype)
            return _Response(url, resp.status, resp.geturl(), ctype, body), resp.headers
    except error.HTTPError as exc:
        ctype = exc.headers.get("Content-Type", "") if exc.headers else ""
        try:
            raw = exc.read(MAX_BYTES)
        except Exception:
            raw = b""
        enc = exc.headers.get("Content-Encoding", "") if exc.headers else ""
        return _Response(url, exc.code, exc.geturl() or url, ctype, _decode(raw, enc, ctype)), exc.headers
    except Exception as exc:  # DNS, TLS, timeout, refused
        return _Response(url, None, url, "", "", f"{type(exc).__name__}: {exc}"), None


# --------------------------------------------------------------------------
# Page analysis


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts: list[str] = []
        self.scripts = 0
        self.noscript_text: list[str] = []
        self._in_noscript = False
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "script":
            self.scripts += 1
        if tag == "noscript":
            self._in_noscript = True
        if tag == "title":
            self._in_title = True
        if tag in self.SKIP:
            self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "noscript":
            self._in_noscript = False
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_noscript:
            self.noscript_text.append(data)
        if not self.depth:
            self.parts.append(data)


def looks_like_html(body: str, content_type: str) -> bool:
    if "html" in (content_type or "").lower():
        return True
    head = body.lstrip()[:200].lower()
    return head.startswith("<!doctype html") or head.startswith("<html")


def analyze(resp: _Response, profile: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "status": resp.status,
        "final_url": resp.final_url if resp.final_url != resp.url else None,
        "content_type": (resp.content_type or "").split(";")[0].strip() or None,
        "error": resp.error,
        "blocked": False,
        "block_reason": None,
        "words": 0,
        "js_only": False,
        "js_only_hurts": False,
        "markdown": False,
        "rate_limited": False,
    }
    if resp.status == 429:
        # Too many requests, from this check: the page wasn't checked, not blocked.
        out["rate_limited"] = True
        return out
    if resp.status is None:
        out["blocked"] = True
        out["block_reason"] = "request failed"
        return out

    body_lower = resp.body[:200_000].lower()
    is_html = looks_like_html(resp.body, resp.content_type)

    if is_html:
        parser = _TextExtractor()
        try:
            parser.feed(resp.body)
        except Exception:
            pass
        text = " ".join(" ".join(parser.parts).split())
        out["words"] = len(text.split())
        out["title"] = " ".join(parser.title.split())[:120] or None
        noscript = " ".join(parser.noscript_text).lower()
        if out["words"] < JS_ONLY_WORDS and (
            parser.scripts or "enable javascript" in noscript
        ):
            out["js_only"] = True
    else:
        out["words"] = len(resp.body.split())
        ctype = (resp.content_type or "").lower()
        if "markdown" in ctype or ("text/plain" in ctype and resp.body.strip()):
            out["markdown"] = True

    challenge = None
    if resp.status in BLOCK_STATUSES or out["words"] < 400:
        for marker, label in CHALLENGE_MARKERS:
            if marker in body_lower:
                challenge = label
                break
    if challenge:
        out["blocked"] = True
        out["block_reason"] = challenge
    elif resp.status in BLOCK_STATUSES:
        out["blocked"] = True
        out["block_reason"] = f"HTTP {resp.status}"
    elif resp.final_url and LOGIN_PATH.search(parse.urlparse(resp.final_url).path or ""):
        if not LOGIN_PATH.search(parse.urlparse(resp.url).path or ""):
            out["blocked"] = True
            out["block_reason"] = "redirected to a login page"

    # A page that only renders with JavaScript is fine for agents that run it.
    if profile.get("renders_js"):
        out["js_only_hurts"] = False
    else:
        out["js_only_hurts"] = bool(out["js_only"])
    return out


# --------------------------------------------------------------------------
# Discovery


def origin_of(url: str) -> str:
    p = parse.urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def docs_base(url: str) -> str:
    """The path prefix that docs pages live under, without a trailing slash."""
    path = parse.urlparse(url).path or "/"
    if not path.endswith("/") and "." in path.rsplit("/", 1)[-1]:
        path = path.rsplit("/", 1)[0] + "/"
    return path.rstrip("/")


def normalize(url: str) -> str:
    p = parse.urlparse(url)
    path = p.path or "/"
    return parse.urlunparse((p.scheme, p.netloc.lower(), path, "", p.query, ""))


def under_base(url: str, origin: str, base: str) -> bool:
    if origin_of(url).lower() != origin.lower():
        return False
    path = parse.urlparse(url).path or "/"
    return not base or path == base or path.startswith(base + "/")


LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)


def sitemap_urls(origin: str, base: str, robots_body: str) -> tuple[list[str], list[str]]:
    """Every URL in the site's sitemaps (two levels of sitemap index)."""
    candidates = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots_body or "")
    candidates += [f"{origin}/sitemap.xml"]
    if base:
        candidates += [f"{origin}{base}/sitemap.xml"]
    seen_maps: list[str] = []
    urls: list[str] = []
    queue = list(dict.fromkeys(candidates))
    depth = {u: 0 for u in queue}
    profile = PROFILE_BY_ID["curl"]
    while queue and len(seen_maps) < 25 and len(urls) < 20_000:
        sm = queue.pop(0)
        if sm in seen_maps:
            continue
        seen_maps.append(sm)
        resp = fetch(sm, profile)
        if resp.status != 200:
            continue
        locs = [parse.unquote(u.replace("&amp;", "&")) for u in LOC_RE.findall(resp.body)]
        if "<sitemapindex" in resp.body[:2000].lower():
            if depth.get(sm, 0) < 2:
                for child in locs:
                    depth[child] = depth.get(sm, 0) + 1
                    queue.append(child)
        else:
            urls.extend(locs)
    found = [s for s in seen_maps if s]
    return list(dict.fromkeys(urls)), found


MD_LINK_RE = re.compile(r"\]\((\S+?)\)")
HREF_RE = re.compile(r"""href\s*=\s*["']([^"'#]+)""", re.I)


# Words a real page might use for what an agent guessed. Used to suggest a
# redirect target; a guess with no real page for its topic gets no suggestion.
SYNONYMS = {
    "getting-started": ["getting-started", "get-started", "quickstart", "quick-start", "start-here"],
    "quickstart": ["quickstart", "quick-start", "get-started", "getting-started"],
    "installation": ["installation", "install", "setup", "set-up"],
    "authentication": ["authentication", "auth", "api-keys", "api-key", "authorization"],
    "errors": ["errors", "error-codes", "error-handling", "error", "troubleshooting"],
    "api-reference": ["api-reference", "api", "reference"],
    "reference": ["reference", "api-reference", "api"],
    "sdks": ["sdks", "sdk", "libraries", "client-libraries"],
    "changelog": ["changelog", "release-notes", "changes"],
}


MAX_SUGGEST_DEPTH = 2  # levels below the docs root; deeper pages are usually one product's


def nearest_page(guess_path: str, real_paths: list[str], base: str = "") -> Optional[str]:
    """The real docs page an agent most likely meant, or None.

    A candidate's last path segment must be the guessed topic or a synonym,
    and it must sit near the top of the docs. The shallowest wins, then the
    preferred synonym.
    """
    topic = guess_path.rstrip("/").rsplit("/", 1)[-1].lower()
    words = SYNONYMS.get(topic)
    if not words or not real_paths:
        return None
    base_depth = base.strip("/").count("/") + 1 if base.strip("/") else 0
    best: Optional[tuple[int, int, int, str]] = None
    for path in real_paths:
        clean = path.strip("/")
        last = clean.rsplit("/", 1)[-1].lower()
        if last not in words:
            continue
        depth = (clean.count("/") + 1 if clean else 0) - base_depth
        if depth < 1 or depth > MAX_SUGGEST_DEPTH:
            continue
        key = (depth, words.index(last), len(path), path)
        if best is None or key < best:
            best = key
    return best[3] if best else None


def pick_pages(start: str, pool: Iterable[str], limit: int) -> list[str]:
    def score(u: str) -> tuple[int, int]:
        path = parse.urlparse(u).path.lower()
        hits = sum(1 for w in PRIORITY_WORDS if w in path)
        return (-hits, len(path))

    chosen = [normalize(start)]
    for url in sorted(set(normalize(u) for u in pool), key=score):
        if len(chosen) >= limit:
            break
        if url not in chosen and not url.endswith((".xml", ".txt", ".json", ".png", ".jpg", ".svg", ".pdf")):
            chosen.append(url)
    return chosen


# --------------------------------------------------------------------------
# Main checks


def main_roots(domain: Optional[str], docs_url: str) -> list[str]:
    """The product's own site, where llms.txt and AGENTS.md often live instead of the docs site.

    `domain` is the product's domain (example.com) or a URL. Without one, a
    docs.<domain> or developer(s).<domain> host gives the domain.
    """
    if not domain:
        host = parse.urlparse(docs_url).netloc
        match = re.match(r"(?:docs|developers?)\.(.+)$", host, re.I)
        if not match:
            return []
        domain = match.group(1)
    if "://" in domain:
        return [origin_of(domain)]
    domain = domain.strip().strip("/").lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return [f"https://{domain}", f"https://www.{domain}"]


def site_file(roots: Iterable[str], name: str, curl: dict[str, Any]) -> list[dict[str, Any]]:
    """Fetch <root>/<name> for each root; ok when it answers 200 with text, not an HTML page."""
    entries: list[dict[str, Any]] = []
    seen_final: set[str] = set()
    for root in dict.fromkeys(roots):
        url = f"{root}/{name}"
        resp = fetch(url, curl)
        ok = resp.status == 200 and bool(resp.body.strip()) and not looks_like_html(resp.body, resp.content_type)
        final = normalize(resp.final_url or url)
        if ok and final in seen_final:
            continue  # example.com/AGENTS.md redirecting to www.example.com/AGENTS.md
        if ok:
            seen_final.add(final)
        entry: dict[str, Any] = {"url": url, "status": resp.status, "ok": ok}
        if resp.final_url and normalize(resp.final_url) != normalize(url):
            entry["final_url"] = resp.final_url
        if resp.status == 429:
            entry["rate_limited"] = True
        entry["_body"] = resp.body if ok else ""
        entries.append(entry)
    return entries


def check(docs_url: str, pages_limit: int, domain: Optional[str] = None) -> dict[str, Any]:
    docs_url = docs_url if "://" in docs_url else f"https://{docs_url}"
    requested_url = docs_url
    # Docs often move (docs.example.com -> example.com/docs). Check where they live now.
    landing = fetch(docs_url, PROFILE_BY_ID["browser"])
    if landing.status == 200 and landing.final_url and normalize(landing.final_url) != normalize(docs_url):
        docs_url = landing.final_url
    origin = origin_of(docs_url)
    base = docs_base(docs_url)
    curl = PROFILE_BY_ID["curl"]

    robots = fetch(f"{origin}/robots.txt", curl)
    robots_body = robots.body if robots.status == 200 else ""
    all_site_urls, sitemaps = sitemap_urls(origin, base, robots_body)
    docs_pool = [u for u in all_site_urls if under_base(u, origin, base)]
    # The URL given may be one docs page rather than the docs root: widen to
    # the parent folder until the sitemap has a few pages under it.
    while base and len(docs_pool) < 3 and all_site_urls:
        base = base.rsplit("/", 1)[0]
        docs_pool = [u for u in all_site_urls if under_base(u, origin, base)]

    docs_roots = [origin, f"{origin}{base}"]
    product_roots = [r for r in main_roots(domain, docs_url) if r.lower() != origin.lower()]
    llms: dict[str, Any] = {}
    llms_links: list[str] = []
    for name in ("llms.txt", "llms-full.txt"):
        llms[name] = site_file(docs_roots + product_roots, name, curl)
        for entry in llms[name]:
            body = entry.pop("_body")
            if entry["ok"] and name == "llms.txt" and not llms_links:
                for link in MD_LINK_RE.findall(body):
                    absolute = parse.urljoin(entry["url"], link)
                    if absolute.startswith("http"):
                        llms_links.append(absolute)
    agents_md = site_file(docs_roots + product_roots, "AGENTS.md", curl)
    for entry in agents_md:
        body = entry.pop("_body")
        if entry["ok"]:
            entry["lines"] = len(body.splitlines())

    discovery = "sitemap"
    if not docs_pool and llms_links:
        docs_pool = [u for u in llms_links if under_base(u, origin, base)]
        discovery = "llms.txt"
    if not docs_pool:
        start = fetch(docs_url, PROFILE_BY_ID["browser"])
        for href in HREF_RE.findall(start.body or ""):
            absolute = parse.urljoin(start.final_url or docs_url, href)
            if under_base(absolute, origin, base):
                docs_pool.append(absolute)
        discovery = "links on the docs page"

    pages = pick_pages(docs_url, docs_pool, pages_limit)

    jobs: list[tuple[str, str]] = [(page, p["id"]) for page in pages for p in PROFILES]
    results: dict[str, dict[str, Any]] = {page: {} for page in pages}
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {
            pool.submit(fetch, page, PROFILE_BY_ID[pid]): (page, pid) for page, pid in jobs
        }
        for fut in cf.as_completed(futures):
            page, pid = futures[fut]
            results[page][pid] = analyze(fut.result(), PROFILE_BY_ID[pid])

    # Markdown copies of pages: <page>.md (and <page>/index.md for a trailing slash).
    def md_variant(page: str) -> dict[str, Any]:
        p = parse.urlparse(page)
        path = p.path or "/"
        candidates = []
        if path.endswith("/"):
            candidates.append(path + "index.md")
            if path != "/":
                candidates.append(path.rstrip("/") + ".md")
        else:
            candidates.append(path + ".md")
        tried = []
        for cand in candidates:
            url = parse.urlunparse((p.scheme, p.netloc, cand, "", "", ""))
            resp = fetch(url, PROFILE_BY_ID["claude-code"])
            ok = resp.status == 200 and not looks_like_html(resp.body, resp.content_type)
            tried.append({"url": url, "status": resp.status, "ok": ok})
            if ok:
                break
        return {"ok": any(t["ok"] for t in tried), "tried": tried}

    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        md = dict(zip(pages, pool.map(md_variant, pages)))

    # llms.txt links that do not resolve (a sample).
    llms_broken: list[dict[str, Any]] = []
    sample = list(dict.fromkeys(llms_links))[:25]
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for url, resp in zip(sample, pool.map(lambda u: fetch(u, curl), sample)):
            if resp.status is None or resp.status >= 400:
                llms_broken.append({"url": url, "status": resp.status})

    # robots.txt rules for the agents' user agents.
    robots_rules: dict[str, Any] = {"found": robots.status == 200}
    if robots_body:
        rp = robotparser.RobotFileParser()
        rp.parse(robots_body.splitlines())
        probe = pages[0]
        for agent in ("Claude-User", "ChatGPT-User", "*"):
            robots_rules[agent] = rp.can_fetch(agent, probe)

    # Paths agents often guess.
    real_docs_paths = sorted(
        {parse.urlparse(u).path or "/" for u in all_site_urls if under_base(u, origin, base)}
    )
    # A file at the docs site's root or docs root isn't a missed guess. One only on
    # the product's main site still is, since agents guess it on the docs site.
    docs_prefixes = tuple(r.lower() + "/" for r in docs_roots)
    llms_found = {
        name for name, entries in llms.items()
        if any(e["ok"] and e["url"].lower().startswith(docs_prefixes) for e in entries)
    }
    guess_urls: list[str] = []
    for name in GUESSED_PATHS:
        if name in llms_found:
            continue  # the file exists at the site root or the docs root
        guess_urls.append(f"{origin}{base}/{name}")
    for name in ORIGIN_GUESSES:
        if name in llms_found:
            continue
        guess_urls.append(f"{origin}/{name}")
    guess_urls = list(dict.fromkeys(guess_urls))
    guesses: list[dict[str, Any]] = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for url, resp in zip(guess_urls, pool.map(lambda u: fetch(u, curl), guess_urls)):
            entry: dict[str, Any] = {"url": url, "status": resp.status}
            if resp.status == 429:
                entry["rate_limited"] = True
            if resp.final_url and resp.final_url != url:
                entry["redirects_to"] = resp.final_url
            if resp.status == 404:
                nearest = nearest_page(parse.urlparse(url).path, real_docs_paths, base)
                if nearest:
                    entry["nearest_page"] = f"{origin}{nearest}"
            guesses.append(entry)
    # An OpenAPI spec in either format is enough.
    if any(g["status"] == 200 for g in guesses if g["url"].endswith(("/openapi.json", "/openapi.yaml"))):
        guesses = [
            g for g in guesses
            if not (g["status"] == 404 and g["url"].endswith(("/openapi.json", "/openapi.yaml")))
        ]

    summary = summarize(pages, results, md, llms, llms_broken, robots_rules, guesses)
    summary["agents_md"] = [e["url"] for e in agents_md if e["ok"]]
    summary["rate_limited"] = len(RATE_LIMITED)
    return {
        "docs_url": docs_url,
        "requested_url": requested_url if requested_url != docs_url else None,
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "discovery": {"method": discovery, "sitemaps": sitemaps, "docs_pages_found": len(docs_pool)},
        "profiles": [{k: p[k] for k in ("id", "label", "agents", "ua", "accept")} for p in PROFILES],
        "pages": [
            {"url": page, "by_profile": results[page], "markdown_copy": md[page]}
            for page in pages
        ],
        "llms": llms,
        "agents_md": agents_md,
        "rate_limited": sorted(set(RATE_LIMITED)),
        "llms_txt_broken_links": llms_broken,
        "llms_txt_links_checked": len(sample),
        "robots": robots_rules,
        "guessed_paths": guesses,
        "summary": summary,
    }


def summarize(
    pages: list[str],
    results: dict[str, dict[str, Any]],
    md: dict[str, Any],
    llms: dict[str, Any],
    llms_broken: list[dict[str, Any]],
    robots_rules: dict[str, Any],
    guesses: list[dict[str, Any]],
) -> dict[str, Any]:
    by_profile: dict[str, Any] = {}
    for p in PROFILES:
        rows = [results[page][p["id"]] for page in pages]
        by_profile[p["id"]] = {
            "label": p["label"],
            "pages": len(rows),
            "readable": sum(
                1
                for r in rows
                if r["status"] == 200 and not r["blocked"] and not r["js_only_hurts"]
            ),
            "rate_limited": [page for page, r in zip(pages, rows) if r.get("rate_limited")],
            "blocked": [page for page, r in zip(pages, rows) if r["blocked"]],
            "empty_without_js": [page for page, r in zip(pages, rows) if r["js_only_hurts"] and not r["blocked"]],
            "errors": [
                {"url": page, "status": r["status"]}
                for page, r in zip(pages, rows)
                if r["status"] not in (None, 200, 429) and not r["blocked"]
            ],
            "markdown_on_request": sum(1 for r in rows if r["markdown"]),
        }
    browser_ok = {
        page for page in pages
        if results[page]["browser"]["status"] == 200 and not results[page]["browser"]["blocked"]
    }
    blocked_only_for_agents = sorted(
        {
            page
            for page in browser_ok
            for pid, r in results[page].items()
            if pid != "browser" and r["blocked"]
        }
    )
    blocked_for_all = sorted(
        page for page in pages if all(r["blocked"] for r in results[page].values())
    )
    return {
        "by_profile": by_profile,
        "blocked_for_agents_but_not_browsers": blocked_only_for_agents,
        "blocked_for_every_profile": blocked_for_all,
        "markdown_copies": sum(1 for v in md.values() if v["ok"]),
        "pages": len(pages),
        "llms_txt": any(e["ok"] for e in llms.get("llms.txt", [])),
        "llms_full_txt": any(e["ok"] for e in llms.get("llms-full.txt", [])),
        "llms_txt_broken_links": len(llms_broken),
        "robots_blocks": [a for a in ("Claude-User", "ChatGPT-User", "*") if robots_rules.get(a) is False],
        "guessed_404": [g["url"] for g in guesses if g["status"] == 404],
        "guessed_not_checked": [g["url"] for g in guesses if g.get("rate_limited")],
    }


# --------------------------------------------------------------------------
# Output


def print_report(data: dict[str, Any]) -> None:
    s = data["summary"]
    print(f"Docs: {data['docs_url']}")
    if data.get("requested_url"):
        print(f"  ({data['requested_url']} redirects here)")
    print(
        f"Pages checked: {s['pages']} (found by {data['discovery']['method']}, "
        f"{data['discovery']['docs_pages_found']} docs pages in total)\n"
    )
    print(f"{'Fetched as':38} {'Readable':>9} {'Blocked':>8} {'Empty':>6} {'Errors':>7} {'MD':>4}")
    for pid, row in s["by_profile"].items():
        print(
            f"{row['label'][:38]:38} {row['readable']:>4}/{row['pages']:<4} "
            f"{len(row['blocked']):>8} {len(row['empty_without_js']):>6} "
            f"{len(row['errors']):>7} {row['markdown_on_request']:>4}"
        )
    print("\nEmpty = no text without JavaScript. MD = Markdown served on request (Accept: text/markdown).")
    if s["blocked_for_agents_but_not_browsers"]:
        print("\nBlocked for agents but not for a browser:")
        for page in s["blocked_for_agents_but_not_browsers"]:
            reasons = {
                PROFILE_BY_ID[pid]["label"]: r["block_reason"]
                for pid, r in next(p for p in data["pages"] if p["url"] == page)["by_profile"].items()
                if r["blocked"]
            }
            print(f"  {page}")
            for label, reason in reasons.items():
                print(f"    {label}: {reason}")
    if s["blocked_for_every_profile"]:
        print("\nBlocked for every profile, the browser one included:")
        for page in s["blocked_for_every_profile"]:
            reason = next(p for p in data["pages"] if p["url"] == page)["by_profile"]["browser"]["block_reason"]
            print(f"  {page} ({reason})")
        print(
            "  A real browser may still get through, because some bot checks look at the\n"
            "  connection as well as the headers. Agents that fetch pages the way this\n"
            "  script does are blocked."
        )
    print(f"\nMarkdown copies (<page>.md): {s['markdown_copies']} of {s['pages']} pages")
    def where(name: str) -> str:
        found = [e["url"] for e in data["llms"].get(name, []) if e["ok"]]
        return f"yes ({', '.join(found)})" if found else "no"

    print(f"llms.txt: {where('llms.txt')}; llms-full.txt: {where('llms-full.txt')}")
    if s["agents_md"]:
        print(f"AGENTS.md: yes ({', '.join(s['agents_md'])}). Fixes add to it rather than publish a new one.")
    else:
        print(f"AGENTS.md: no (tried {', '.join(e['url'] for e in data['agents_md'])})")
    if data["llms_txt_links_checked"]:
        print(
            f"llms.txt links that don't resolve: {s['llms_txt_broken_links']} "
            f"of {data['llms_txt_links_checked']} checked"
        )
    if s["robots_blocks"]:
        print(f"robots.txt disallows the docs for: {', '.join(s['robots_blocks'])}")
    if s["rate_limited"]:
        print(
            f"\nRate limited (HTTP 429) on {s['rate_limited']} requests, after waiting and retrying."
            "\n  Those weren't checked: they are not blocked or missing. Run again later,"
            "\n  or with a longer --delay, before reporting them."
        )
    if s["guessed_404"]:
        print("\nPaths agents often try that return 404:")
        for g in data["guessed_paths"]:
            if g["status"] == 404:
                hint = f"  -> redirect to {g['nearest_page']}" if g.get("nearest_page") else ""
                print(f"  {g['url']}{hint}")


def main(argv: Optional[list[str]] = None) -> int:
    global DELAY
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("docs_url", help="Docs home, e.g. https://example.com/docs")
    parser.add_argument("--pages", type=int, default=15, help="How many docs pages to check (default 15)")
    parser.add_argument("--domain", help="The product's main domain, e.g. example.com, to look for llms.txt and AGENTS.md there too")
    parser.add_argument("--delay", type=float, default=DELAY, help=f"Seconds between requests to one host (default {DELAY})")
    parser.add_argument("--out", help="Write the full results as JSON to this file")
    args = parser.parse_args(argv)

    DELAY = max(0.0, args.delay)
    data = check(args.docs_url, max(1, min(args.pages, 60)), args.domain)
    if args.out:
        import os

        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    print_report(data)
    if args.out:
        print(f"\nFull results: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
