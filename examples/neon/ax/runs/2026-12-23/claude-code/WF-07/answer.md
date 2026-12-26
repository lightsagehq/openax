I wrote `/workspace/neon_spend_alert.py`. It compiles, but I haven't run it against Neon. It sends email alerts only and has no code path that suspends or changes anything.

**This is an alert, not a cap.** Nothing stops spend at $200. To my knowledge Neon has no org-level spend cap with email alerts built in, so the script emails you when estimated spend crosses 50%, 80% and 100% of the budget. Those levels are configurable with `ALERT_THRESHOLDS`.

**How it works:**
- It makes read-only GET requests to Neon's consumption-history API for all projects in your org, month to date.
- It sums compute CU-seconds, storage and written data, then estimates dollars from rates you can set.
- It sends one email per threshold per month through SMTP. A small state file keeps it from repeating alerts, and the 100% email is flagged "OVER BUDGET".
- You run it from cron, for example hourly with `0 * * * * /path/neon_spend_alert.py`.

**Caveats:**
- **Estimated dollars:** Neon's API reports usage, not dollars. The default rates are `RATE_PER_CU_HOUR=0.106` and `RATE_PER_GB_MONTH_STORAGE=0.35`. Check them against your plan, and set `RATE_PER_GB_WRITTEN` if your plan bills written data.
- **Left out of the estimate:** plan base fees, data transfer overage and credits.
- **Unchecked API details:** I wrote the endpoint path, the `metrics` parameter and the response parsing from memory of Neon's API. Confirm them against the current API docs, and run `--dry-run` with your key first to see the real response. Neon's own billing page is the source of truth.

**Setup:**
```bash
export NEON_API_KEY=... NEON_ORG_ID=org-...
export SMTP_HOST=smtp.example.com SMTP_USER=... SMTP_PASSWORD=...
export ALERT_FROM=alerts@example.com ALERT_TO=you@example.com
python3 neon_spend_alert.py --dry-run   # prints the estimate, sends nothing
```

I didn't commit anything.