#!/usr/bin/env python3
"""Check that every URL in one or more Markdown files resolves.

    python3 check_links.py ax/agents-md/AGENTS.md ax/agents-md/llms.txt

Fetches each http(s) URL the way a coding agent does and prints the ones that
don't return 200. Exits 1 if any are broken. URLs with placeholders such as
`{id}` or `<id>` are skipped.
"""

from __future__ import annotations

import concurrent.futures as cf
import re
import sys
from typing import Optional
from urllib import error, request

UA = "Claude-User (claude-code/2.1.296; +https://support.anthropic.com/)"
URL_RE = re.compile(r"https?://[^\s<>()\[\]\"'`|\\^]+")
TRAILING = ".,;:!?*_~)>]}'\""


def status(url: str) -> Optional[int]:
    req = request.Request(url, headers={"User-Agent": UA, "Accept": "text/markdown, text/html, */*"})
    try:
        with request.urlopen(req, timeout=20) as resp:
            return resp.status
    except error.HTTPError as exc:
        return exc.code
    except Exception:
        return None


def main(argv: Optional[list[str]] = None) -> int:
    paths = argv if argv is not None else sys.argv[1:]
    if not paths:
        print(__doc__)
        return 2
    urls: list[str] = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            for raw in URL_RE.findall(fh.read()):
                url = raw.rstrip(TRAILING)
                if url.count("(") < url.count(")"):
                    url = url[: url.rfind(")")]
                if re.search(r"[{}]|%7B|<|>", url):
                    continue
                urls.append(url)
    urls = list(dict.fromkeys(urls))
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(zip(urls, pool.map(status, urls)))
    bad = [(u, s) for u, s in results if s != 200]
    print(f"{len(urls)} URLs checked, {len(bad)} broken.")
    for url, code in bad:
        print(f"  {code if code is not None else 'error'}  {url}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
