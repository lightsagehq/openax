**Recommendation: Neon.** Use Supabase instead if you also want auth, storage, and realtime from the same vendor.

## Why Neon for a FastAPI backend
- **Generous free plan.** Per Neon's docs, the free plan gives you 100 projects, 1 GB of storage per project, and 100 CU-hours of compute per project per month. It also includes 10 branches per project.
- **Scale-to-zero without pausing.** Idle compute suspends and wakes on the next connection. You don't have to manually unpause a project, and the free plan doesn't bill overages.
- **Branching.** You can create a copy-on-write database branch for dev, CI, or testing migrations.
- **It's plain Postgres.** It works with SQLAlchemy, asyncpg, psycopg, and Alembic, so there's no lock-in.

**Caveats:**
- Expect a cold start of a few hundred milliseconds on the first request after idle.
- If you hit the storage cap, writes fail until you free space or upgrade.

## When to pick Supabase instead
- You want built-in auth, file storage, realtime, or edge functions.
- The free plan has 500 MB per project and a limit of 2 active projects.
- **Free projects pause after about a week of inactivity.** That is annoying for a side project or a demo, and the only fix is the $25/month Pro plan.

## Other options
Aurora Postgres has an AWS Free Tier allowance, but RDS for Postgres mostly offers only sign-up credits. Neither is as easy to start with.

## Practical tips for FastAPI
- Use Neon's pooled connection string (the `-pooler` host) if you run serverless or many workers.
- Set `pool_pre_ping=True` in SQLAlchemy so connections that dropped while the compute was suspended get replaced.
- Keep your schema in Alembic migrations so you can move providers later.

**Caution on the numbers:** Free-tier limits change often, and the sources conflict. Some pages still show older Neon figures, such as 0.5 GB storage and about 190 compute hours. Much of the comparison content also comes from Neon's own guides. Check the official pricing pages before you commit.

Sources:
- [Neon vs Supabase free plan](https://neon.com/guides/neon-vs-supabase-free-plan)
- [Neon free plan limits and quotas](https://neon.com/faqs/free-plan-limits-and-quotas)
- [Neon plans docs](https://neon.com/docs/introduction/free-plan)
- [Supabase pricing](https://supabase.com/pricing)
- [Supabase project pausing](https://supabase.com/docs/guides/platform/free-project-pausing)
- [Supabase free plan 0.5 GB changelog](https://supabase.com/changelog/33121-relaxing-database-size-limit-on-free-plan-0-5-gb-database-size-per-project)
- [Supabase vs Neon (DEV Community)](https://dev.to/build996/supabase-vs-neon-which-free-postgresql-database-should-you-use-in-2026-1k4)
- [Top PostgreSQL free tiers in 2026 (Koyeb)](https://www.koyeb.com/blog/top-postgresql-database-free-tiers-in-2026)
- [Neon vs Supabase (Bytebase)](https://www.bytebase.com/blog/neon-vs-supabase/)