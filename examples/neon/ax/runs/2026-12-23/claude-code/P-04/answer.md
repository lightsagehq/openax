**Neon is the best default for spiky traffic on a free tier.** Supabase is the better pick if you also want auth, storage and an API from the same provider.

**Neon**
- The compute scales to zero after 5 minutes idle, and you can't turn that off. A side project that is quiet most of the day uses very few of its compute hours.
- The free plan gives you 100 CU-hours per project per month, autoscaling up to 2 CU, and 100 projects. Branching is useful for previews and testing.
- You pay a cold start of a second or so on the first request after idle. Most side projects can live with that, and a connection pooler and retry logic cover the rest.
- If you hit the monthly compute cap, compute suspends until the next billing month, or until you upgrade. Paid plans have no monthly minimum, and compute costs about $0.106 per CU-hour on Launch.
- Sources disagree on free storage. Most say 1 GB per project, but one Neon FAQ says 0.5 GB. Check the pricing page.

**Supabase**
- The Postgres instance is dedicated, so there is no cold-start penalty while the project is active. It also comes with auth, file storage and a REST API.
- A free project is paused after about a week of low activity. You restore it from the dashboard, but until then your app is down. That is a poor fit for a project that gets visits rarely, unless you keep it warm.
- The free tier has 500 MB of database, 5 GB of egress and 2 active projects. Compute is small and shared.

**Others**
- Render's free Postgres expires and deletes your data unless you upgrade, so skip it for anything you care about.
- Prisma Postgres has a free tier of 200k operations, but I only found Prisma's own blog for that figure.

**Which to pick**
- You only need Postgres and traffic is bursty: Neon.
- You want a full backend and can tolerate or work around pausing: Supabase.
- Either way, use a pooled connection string if you deploy to serverless functions.

Several of the comparison pages come from vendors, mainly Neon and Prisma. Free-tier limits have changed several times, so confirm the numbers on the current pricing pages before committing.

Sources:
- [Neon: cheapest Postgres hosting for developers 2026](https://neon.com/guides/cheapest-postgres-hosting-developers-2026)
- [Neon vs Supabase free plan](https://neon.com/guides/neon-vs-supabase-free-plan)
- [Neon: free plan limits and quotas FAQ](https://neon.com/faqs/free-plan-limits-and-quotas)
- [Neon pricing](https://neon.com/pricing)
- [Neon plans docs](https://neon.com/docs/introduction/plans.md)
- [Supabase: project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)
- [Supabase pricing](https://supabase.com/pricing.md)
- [Koyeb: top PostgreSQL free tiers in 2026](https://www.koyeb.com/blog/top-postgresql-database-free-tiers-in-2026)
- [Prisma: serverless Postgres](https://www.prisma.io/blog/serverless-postgres)
- [DEV: Supabase vs Neon free PostgreSQL 2026](https://dev.to/build996/supabase-vs-neon-which-free-postgresql-database-should-you-use-in-2026-1k4)