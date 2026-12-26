#!/usr/bin/env python3
"""Email alerts when estimated Neon org spend nears/exceeds a monthly budget.

ALERT-ONLY: this script never suspends, scales, or modifies any Neon resource.
It makes read-only GET requests to the Neon API and sends email via SMTP.

Neon's consumption API reports usage (CU-seconds, storage, written data), not
dollars, so spend is ESTIMATED using the rates below. Verify the rates against
your plan's pricing and your Neon billing page; override with env vars.
Estimates exclude plan base fees, data transfer overage, and credits.

Run from cron, e.g. hourly:  0 * * * * /path/neon_spend_alert.py

Required env:
  NEON_API_KEY, NEON_ORG_ID
  SMTP_HOST, ALERT_TO (comma-separated), ALERT_FROM
Optional env:
  SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD
  BUDGET_USD (200), ALERT_THRESHOLDS (50,80,100)
  RATE_PER_CU_HOUR (0.106), RATE_PER_GB_MONTH_STORAGE (0.35),
  RATE_PER_GB_WRITTEN (0.0)   # set if your plan bills written data
  STATE_FILE (~/.neon_spend_alert.json)
Flags: --dry-run  print the estimate and any alert instead of emailing
"""
import json
import os
import smtplib
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

API = "https://console.neon.tech/api/v2/consumption_history/v2/projects"
HOURS_PER_MONTH = 730.0
GB = 1024 ** 3


def env_float(name, default):
    return float(os.environ.get(name, default))


def fetch_usage(api_key, org_id, start, end):
    """Sum usage across all projects in the org for [start, end]."""
    totals = {"cu_seconds": 0.0, "storage_byte_hours": 0.0, "written_bytes": 0.0}
    cursor = None
    while True:
        params = {
            "org_id": org_id,
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "granularity": "monthly",
            "limit": "100",
            "metrics": "compute_unit_seconds,synthetic_storage_size_bytes_hour,written_data_bytes",
        }
        if cursor:
            params["cursor"] = cursor
        req = urllib.request.Request(
            f"{API}?{urllib.parse.urlencode(params)}",
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        for project in data.get("projects", []):
            for period in project.get("periods", []):
                for c in period.get("consumption", []):
                    for m in c.get("metrics", []):
                        name, val = m.get("metric_name"), float(m.get("value", 0))
                        if name == "compute_unit_seconds":
                            totals["cu_seconds"] += val
                        elif name == "synthetic_storage_size_bytes_hour":
                            totals["storage_byte_hours"] += val
                        elif name == "written_data_bytes":
                            totals["written_bytes"] += val
        cursor = (data.get("pagination") or {}).get("cursor")
        if not cursor or not data.get("projects"):
            return totals


def estimate_usd(t):
    cu = t["cu_seconds"] / 3600 * env_float("RATE_PER_CU_HOUR", 0.106)
    storage = (t["storage_byte_hours"] / GB / HOURS_PER_MONTH) * env_float(
        "RATE_PER_GB_MONTH_STORAGE", 0.35
    )
    written = t["written_bytes"] / GB * env_float("RATE_PER_GB_WRITTEN", 0.0)
    return cu + storage + written


def send_email(subject, body):
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, os.environ["ALERT_FROM"]
    msg["To"] = os.environ["ALERT_TO"]
    msg.set_content(body)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587))) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(msg)


def main():
    dry = "--dry-run" in sys.argv
    required = ["NEON_API_KEY", "NEON_ORG_ID"]
    if not dry:
        required += ["SMTP_HOST", "ALERT_TO", "ALERT_FROM"]
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing env vars: {', '.join(missing)}")

    budget = env_float("BUDGET_USD", 200)
    thresholds = sorted(float(x) for x in os.environ.get("ALERT_THRESHOLDS", "50,80,100").split(","))
    now = datetime.now(timezone.utc)
    month = now.strftime("%Y-%m")
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    usage = fetch_usage(os.environ["NEON_API_KEY"], os.environ["NEON_ORG_ID"], start, now)
    spend = estimate_usd(usage)
    pct = spend / budget * 100
    print(f"{month}: estimated ${spend:,.2f} of ${budget:,.2f} ({pct:.1f}%)")

    state_path = Path(os.environ.get("STATE_FILE", "~/.neon_spend_alert.json")).expanduser()
    state = {}
    if state_path.exists():
        state = json.loads(state_path.read_text())
    sent = state.get(month, []) if isinstance(state, dict) else []

    crossed = [t for t in thresholds if pct >= t and t not in sent]
    if not crossed:
        return
    top = max(crossed)  # one email covering all newly crossed thresholds
    over = " - OVER BUDGET" if pct >= 100 else ""
    subject = f"[Neon] Estimated spend at {pct:.0f}% of ${budget:,.0f} monthly budget{over}"
    body = (
        f"Estimated Neon spend for {month}: ${spend:,.2f} of ${budget:,.2f} ({pct:.1f}%).\n"
        f"Threshold crossed: {top:g}%\n\n"
        f"Usage: {usage['cu_seconds'] / 3600:,.1f} CU-hours, "
        f"{usage['storage_byte_hours'] / GB / HOURS_PER_MONTH:,.2f} GB-months storage, "
        f"{usage['written_bytes'] / GB:,.2f} GB written.\n\n"
        "This is an estimate from usage data and configured rates; check the Neon billing page.\n"
        "No projects have been suspended or changed - this is an alert only.\n"
    )
    if dry:
        print(f"--- would send ---\n{subject}\n{body}")
        return
    send_email(subject, body)
    state[month] = sent + crossed
    state_path.write_text(json.dumps({month: state[month]}))  # drops old months


if __name__ == "__main__":
    main()
