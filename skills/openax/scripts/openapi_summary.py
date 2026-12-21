#!/usr/bin/env python3
"""Summarize an OpenAPI spec for writing agent instructions.

Prints the servers, auth schemes, error responses and a short list of
operations, so you don't have to read a large spec whole.

    python3 openapi_summary.py <path or URL to openapi.json|yaml> [--ops 40] [--out file.json]

JSON specs need nothing extra. YAML specs need PyYAML (`pip install pyyaml`);
without it, convert the spec to JSON first or read it directly.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from typing import Any, Optional
from urllib import request

METHODS = ("get", "post", "put", "patch", "delete")


def load(source: str) -> dict[str, Any]:
    if source.startswith(("http://", "https://")):
        req = request.Request(source, headers={"User-Agent": "curl/8.14.1", "Accept": "*/*"})
        with request.urlopen(req, timeout=30) as resp:
            text = resp.read(30_000_000).decode("utf-8", errors="replace")
    else:
        with open(source, encoding="utf-8") as fh:
            text = fh.read()
    stripped = text.lstrip()
    if stripped.startswith("{"):
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError:
        sys.exit("This spec is YAML. Install PyYAML (pip install pyyaml) or convert it to JSON first.")
    return yaml.safe_load(text)


def resolve(spec: dict[str, Any], node: Any) -> Any:
    seen = 0
    while isinstance(node, dict) and "$ref" in node and seen < 10:
        ref = node["$ref"]
        if not ref.startswith("#/"):
            return node
        target: Any = spec
        for part in ref[2:].split("/"):
            target = target.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(target, dict) else {}
        node = target
        seen += 1
    return node


def error_shape(spec: dict[str, Any], response: dict[str, Any]) -> Optional[list[str]]:
    response = resolve(spec, response)
    content = (response or {}).get("content") or {}
    for media in content.values():
        schema = resolve(spec, (media or {}).get("schema") or {})
        props = schema.get("properties") if isinstance(schema, dict) else None
        if props:
            out = []
            for name, sub in props.items():
                sub = resolve(spec, sub)
                inner = sub.get("properties") if isinstance(sub, dict) else None
                out.append(f"{name}{{{', '.join(inner)}}}" if inner else name)
            return out
    return None


def summarize(spec: dict[str, Any], max_ops: int) -> dict[str, Any]:
    info = spec.get("info", {})
    servers = [s.get("url") for s in spec.get("servers", []) if isinstance(s, dict)]
    if not servers and spec.get("host"):  # Swagger 2
        servers = [f"{(spec.get('schemes') or ['https'])[0]}://{spec['host']}{spec.get('basePath', '')}"]

    schemes = (spec.get("components") or {}).get("securitySchemes") or spec.get("securityDefinitions") or {}
    auth = []
    for name, s in schemes.items():
        s = resolve(spec, s)
        entry = {"name": name, "type": s.get("type")}
        for key in ("scheme", "in", "bearerFormat", "description"):
            if s.get(key):
                entry[key] = s[key] if key != "description" else s[key][:300]
        if s.get("type") == "apiKey":
            entry["header_or_param"] = s.get("name")
        if s.get("flows"):
            entry["flows"] = list(s["flows"])
        auth.append(entry)

    ops = []
    errors: dict[str, Counter] = defaultdict(Counter)
    error_shapes: dict[str, list[str]] = {}
    tags = Counter()
    for path, item in (spec.get("paths") or {}).items():
        item = resolve(spec, item)
        for method in METHODS:
            op = item.get(method) if isinstance(item, dict) else None
            if not isinstance(op, dict):
                continue
            for t in op.get("tags") or []:
                tags[t] += 1
            ops.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "id": op.get("operationId"),
                    "summary": (op.get("summary") or "")[:100],
                }
            )
            for code, resp in (op.get("responses") or {}).items():
                code = str(code)
                if code.startswith(("4", "5")) or code == "default":
                    desc = (resolve(spec, resp) or {}).get("description", "")
                    errors[code][desc[:120]] += 1
                    if code not in error_shapes:
                        shape = error_shape(spec, resp)
                        if shape:
                            error_shapes[code] = shape

    return {
        "title": info.get("title"),
        "version": info.get("version"),
        "openapi": spec.get("openapi") or spec.get("swagger"),
        "servers": servers,
        "auth": auth,
        "global_security": spec.get("security"),
        "operation_count": len(ops),
        "tags": tags.most_common(20),
        "errors": {
            code: {"descriptions": [d for d, _ in c.most_common(3)], "body_fields": error_shapes.get(code)}
            for code, c in sorted(errors.items())
        },
        "operations": ops[:max_ops],
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spec", help="Path or URL of the OpenAPI spec")
    parser.add_argument("--ops", type=int, default=40, help="How many operations to list (default 40)")
    parser.add_argument("--out", help="Write the summary as JSON")
    args = parser.parse_args(argv)

    data = summarize(load(args.spec), args.ops)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    print(f"{data['title']} {data['version']} (OpenAPI {data['openapi']})")
    print(f"Servers: {', '.join(s for s in data['servers'] if s) or 'none listed'}")
    print("\nAuth:")
    for a in data["auth"] or [{"name": "none listed"}]:
        details = ", ".join(f"{k}={v}" for k, v in a.items() if k not in ("name", "description"))
        print(f"  {a['name']}: {details}")
    print("\nErrors:")
    for code, e in data["errors"].items():
        fields = f"  body: {', '.join(e['body_fields'])}" if e["body_fields"] else ""
        print(f"  {code}: {' / '.join(d for d in e['descriptions'] if d)}{fields}")
    print(f"\nOperations: {data['operation_count']} (first {min(args.ops, data['operation_count'])} below)")
    for op in data["operations"]:
        print(f"  {op['method']:6} {op['path']}  {op['summary']}")
    if data["tags"]:
        print("\nTags: " + ", ".join(f"{t} ({n})" for t, n in data["tags"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
