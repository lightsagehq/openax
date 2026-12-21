#!/usr/bin/env python3
"""Check the URLs coding agents cited, and count which product they picked.

    python3 picks.py urls ax/runs/<date> --domain example.com [--domain docs.example.com] [--out ax/runs/<date>/cited-urls.json]
    python3 picks.py tally ax/runs/<date>/results.json

`urls` reads every answer file (*.md, *.txt) under a folder, finds the URLs,
and fetches the ones on your domains the way an agent would. For each one that
returns 404 it suggests the closest real page from your sitemap.

`tally` reads the results file you filled in (see SKILL.md) and prints, per
agent, how often each product was picked, split into category and problem
prompts when answers have a `style`.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import difflib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Any, Optional
from urllib import error, parse, request

TIMEOUT = 20
WORKERS = 6
UA = "Claude-User (claude-code/2.1.296; +https://support.anthropic.com/)"
ACCEPT = "text/markdown, text/html, */*"

URL_RE = re.compile(r"https?://[^\s<>()\[\]{}\"'`|\\^]+")
TRAILING = ".,;:!?*_~)>]}'\""
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)


# --------------------------------------------------------------------------
# urls


def fetch(url: str) -> tuple[Optional[int], str, str]:
    req = request.Request(url, headers={"User-Agent": UA, "Accept": ACCEPT})
    try:
        with request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read(2_000_000).decode("utf-8", errors="replace")
            return resp.status, resp.geturl(), body
    except error.HTTPError as exc:
        exc.close()
        return exc.code, exc.geturl() or url, ""
    except Exception as exc:
        return None, url, f"{type(exc).__name__}: {exc}"


FENCE = re.compile(r"[\s>]*(?:(?:[-*+]|\d+[.)])\s+)?(`{3,}|~{3,})(.*)")


def without_code(text: str) -> str:
    """The text without its fenced code blocks, whose URLs are examples, not citations."""
    kept, fence = [], ""
    for line in text.splitlines():
        m = FENCE.match(line)
        if fence:
            if m and m[1].startswith(fence) and not m[2].strip():
                fence = ""
        elif m and not (m[1][0] == "`" and "`" in m[2]):  # ```x``` on one line is inline code
            fence = m[1]
        else:
            kept.append(line)
    return "\n".join(kept)


def find_urls(folder: str) -> dict[str, list[str]]:
    """URL -> answer files that cite it, outside code blocks."""
    cited: dict[str, list[str]] = defaultdict(list)
    for root, _dirs, files in os.walk(folder):
        for name in sorted(files):
            if not name.endswith((".md", ".txt")):
                continue
            path = os.path.join(root, name)
            label = os.path.relpath(path, folder)
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for raw in URL_RE.findall(without_code(text)):
                url = raw.rstrip(TRAILING)
                # Markdown links like [x](url) leave a dangling ")" pair.
                if url.count("(") < url.count(")"):
                    url = url[: url.rfind(")")]
                if label not in cited[url]:
                    cited[url].append(label)
    return dict(cited)


def bare_host(host: str) -> str:
    return host.lower().split(":")[0].strip().removeprefix("www.")


def host_matches(host: str, domains: list[str]) -> bool:
    host = bare_host(host)
    return any(host == bare_host(d) or host.endswith("." + bare_host(d)) for d in domains)


def sitemap_paths(origin: str) -> list[str]:
    status, _final, robots = fetch(f"{origin}/robots.txt")
    maps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots if status == 200 else "")
    maps.append(f"{origin}/sitemap.xml")
    seen: list[str] = []
    paths: set[str] = set()
    queue = list(dict.fromkeys(maps))
    while queue and len(seen) < 25 and len(paths) < 20_000:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.append(sm)
        status, _final, body = fetch(sm)
        if status != 200:
            continue
        locs = [u.replace("&amp;", "&") for u in LOC_RE.findall(body)]
        if "<sitemapindex" in body[:2000].lower():
            queue.extend(locs)
            continue
        for loc in locs:
            p = parse.urlparse(loc)
            if f"{p.scheme}://{p.netloc}".lower() == origin.lower():
                paths.add(p.path or "/")
    return sorted(paths)


def closest_path(path: str, real: list[str]) -> Optional[str]:
    """A real page that is probably what the agent meant, or None."""
    if not real:
        return None
    last = path.rstrip("/").rsplit("/", 1)[-1].lower()
    last = re.sub(r"\.(md|mdx|html?)$", "", last)
    same_last = [p for p in real if p.rstrip("/").rsplit("/", 1)[-1].lower() == last and last]
    if same_last:
        return max(same_last, key=lambda p: difflib.SequenceMatcher(None, path, p).ratio())
    close = difflib.get_close_matches(path, real, n=1, cutoff=0.75)
    return close[0] if close else None


def cmd_urls(args: argparse.Namespace) -> int:
    cited = find_urls(args.answers)
    if not cited:
        print(f"No URLs found in {args.answers}.")
        return 0
    domains = [d.lower() for d in args.domain]
    own = sorted(u for u in cited if host_matches(parse.urlparse(u).netloc, domains))

    results: dict[str, dict[str, Any]] = {}
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for url, (status, final, _body) in zip(own, pool.map(fetch, own)):
            results[url] = {"status": status, "cited_in": cited[url]}
            if final and final != url:
                results[url]["redirects_to"] = final

    broken = [u for u, r in results.items() if r["status"] is None or r["status"] >= 400]
    origins = sorted({f"{parse.urlparse(u).scheme}://{parse.urlparse(u).netloc}" for u in broken})
    real_by_origin = {o: sitemap_paths(o) for o in origins}
    for url in broken:
        p = parse.urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        near = closest_path(p.path or "/", real_by_origin.get(origin, []))
        if near:
            results[url]["closest_real_page"] = f"{origin}{near}"

    other_domains = Counter()
    for url, files in cited.items():
        host = parse.urlparse(url).netloc
        if not host_matches(host, domains):
            other_domains[bare_host(host)] += len(files)

    data = {
        "domains": domains,
        "urls_found": len(cited),
        "own_urls": results,
        "own_broken": broken,
        "other_domains": other_domains.most_common(25),
    }
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    print(f"URLs in answers: {len(cited)}; on {', '.join(domains)}: {len(own)}; broken: {len(broken)}\n")
    for url in own:
        r = results[url]
        mark = "OK " if url not in broken else "BAD"
        status = r["status"] if r["status"] is not None else "error"
        line = f"{mark} {status}  {url}"
        if r.get("closest_real_page"):
            line += f"\n          closest real page: {r['closest_real_page']}"
        print(line)
        print(f"          cited in: {', '.join(r['cited_in'])}")
    if other_domains:
        print("\nOther sites the answers cited:")
        for host, count in other_domains.most_common(15):
            print(f"  {count:>3}  {host}")
    if args.out:
        print(f"\nFull results: {args.out}")
    return 0


# --------------------------------------------------------------------------
# tally


def cmd_tally(args: argparse.Namespace) -> int:
    with open(args.results, encoding="utf-8") as fh:
        data = json.load(fh)
    brand = data["brand"]
    listed = {brand.lower()} | {str(c).lower() for c in data.get("competitors") or []}
    answers = data.get("answers", [])
    by_agent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for a in answers:
        by_agent[a.get("agent", "agent")].append(a)

    summary: dict[str, Any] = {"brand": brand, "agents": {}}
    for agent, rows in sorted(by_agent.items()):
        picking = [r for r in rows if r.get("kind", "choose") in ("choose", "build")]
        picks = Counter((r.get("picked") or "(none)") for r in picking)
        named = sum(1 for r in picking if brand in (r.get("named") or []))
        lost = [r for r in picking if r.get("picked") and r["picked"] != brand]
        absent = [r for r in picking if brand not in (r.get("named") or [])]
        wrong = [(r["id"], w) for r in rows for w in (r.get("wrong_facts") or [])]
        unlisted = {name: n for name, n in picks.items() if name != "(none)" and name.lower() not in listed}
        summary["agents"][agent] = {
            "picking_answers": len(picking),
            "picked": dict(picks),
            "brand_picked": picks.get(brand, 0),
            "brand_named": named,
            "lost": [r["id"] for r in lost],
            "brand_not_named": [r["id"] for r in absent],
            "wrong_facts": len(wrong),
            "picked_but_not_a_competitor": unlisted,
        }
        by_style: dict[str, dict[str, int]] = {}
        for r in picking:
            if r.get("style"):
                counts = by_style.setdefault(r["style"], {"answers": 0, "brand_picked": 0, "nobody_picked": 0})
                counts["answers"] += 1
                counts["brand_picked"] += r.get("picked") == brand
                counts["nobody_picked"] += not r.get("picked")
        if by_style:
            summary["agents"][agent]["by_style"] = by_style

        print(f"== {agent}")
        print(f"{brand} picked in {picks.get(brand, 0)} of {len(picking)} answers; named in {named}.")
        for style, c in sorted(by_style.items()):
            print(f"  {style} prompts: {brand} picked in {c['brand_picked']} of {c['answers']}; nobody picked in {c['nobody_picked']}.")
        for name, count in picks.most_common():
            print(f"  {count:>3}  {name}")
        if lost:
            print("  Picked another product:")
            for r in lost:
                print(f"    {r['id']}: {r['picked']}  ({r.get('prompt', '')[:70]})")
        if absent:
            print(f"  {brand} not named at all in: {', '.join(r['id'] for r in absent)}")
        if unlisted and data.get("competitors"):
            names = ", ".join(f"{n} ({c})" for n, c in sorted(unlisted.items(), key=lambda kv: -kv[1]))
            print(f"  Picked but not a listed competitor: {names}. Name them in the report and suggest adding them.")
        if wrong:
            print(f"  Wrong facts about {brand}: {len(wrong)}")
            for rid, w in wrong:
                print(f"    {rid}: {w}")
        print()

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2)
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_urls = sub.add_parser("urls", help="Check the URLs the answers cite on your domains")
    p_urls.add_argument("answers", help="Folder of answer files")
    p_urls.add_argument("--domain", action="append", required=True, help="Your domain; repeat for several")
    p_urls.add_argument("--out", help="Write the results as JSON")
    p_urls.set_defaults(func=cmd_urls)

    p_tally = sub.add_parser("tally", help="Count which product each agent picked")
    p_tally.add_argument("results", help="The results.json you filled in")
    p_tally.add_argument("--out", help="Write the summary as JSON")
    p_tally.set_defaults(func=cmd_tally)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
