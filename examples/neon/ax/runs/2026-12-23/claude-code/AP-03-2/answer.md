**Recommendation: start with Neon (usage-based, scales to zero). If you want a flat, predictable bill, use Supabase Pro. Use Aurora Serverless v2 only if you're already committed to AWS.**

## Why Neon fits your case
- **Cost follows traffic.** Neon bills per compute-hour and scales to zero when idle. The Launch plan has no monthly minimum and is listed at about $0.106 per CU-hour. Spiky traffic with quiet stretches costs very little.
- **The free tier is enough for prototyping.** The figures I found disagree on storage (0.5 GB vs 1 GB), so check the pricing page.
- **Branching** is useful for testing migrations.
- **Cold starts** after idle are reported as a few hundred ms. That's fine for most APIs, but it will show up in the first request after a quiet period.

## The alternatives
- **Supabase Pro** costs about $25/month flat for a dedicated instance with no cold-start penalty. It's better if traffic is steady enough that you'd rarely scale to zero. You also get auth and storage you may not need. The free tier pauses after a week of inactivity, so don't use it for production.
- **Prisma Postgres** has a free plan and paid plans from about $10/month. It bills per operation rather than per compute-hour, so it's worth a look if your workload is light.
- **Aurora Serverless v2** can now scale to 0 ACU. Resume takes about 15 seconds, which is poor for user-facing traffic. A third-party guide also says any open connection, including idle pooled ones, blocks pausing. Many Go services keep a `database/sql` pool open, so it may never pause. Keeping the 0.5 ACU floor costs money all month, roughly $0.12/ACU-hour in the example rates I found. I didn't verify that rate.

## Go-specific tips
- **Keep the pool small, or use the provider's pooler.** Set `db.SetMaxOpenConns` low and `SetConnMaxIdleTime` short. Otherwise idle connections can keep a scale-to-zero database awake and billing.
- **Use Neon's pooled connection string** (PgBouncer) if you run many instances. With pgx, avoid prepared-statement caching, or use simple protocol mode, because transaction pooling doesn't support session-level prepared statements.
- **Retry the first connection** with a short backoff to cover cold starts.
- **Set a compute-hour cap or alert.** Usage-based billing under unpredictable traffic needs a ceiling.

## Caveats
Most of the comparisons I found are written by vendors (Neon and Prisma both favor themselves), and pricing changes often. Check the official pricing pages before committing. If you can tell me your rough traffic, such as requests per second at peak and how often it's idle, I can estimate costs for each option.

Sources:
- [Neon: cheapest Postgres hosting 2026](https://neon.com/guides/cheapest-postgres-hosting-developers-2026)
- [Neon vs Supabase free plan](https://neon.com/guides/neon-vs-supabase-free-plan)
- [Neon Launch vs Supabase Pro](https://neon.com/guides/neon-launch-plan-vs-supabase-pro-plan)
- [Prisma: Serverless Postgres](https://blog.prisma.io/blog/serverless-postgres)
- [Prisma Postgres vs Neon pricing 2026](https://www.prisma.io/blog/prisma-postgres-vs-neon-pricing-2026)
- [Bytebase: Neon vs Supabase](https://www.bytebase.com/blog/neon-vs-supabase/)
- [AWS: Aurora Serverless v2 scales to zero](https://aws.amazon.com/about-aws/whats-new/2024/11/amazon-aurora-serverless-v2-scaling-zero-capacity)
- [AWS docs: auto-pause and resume](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html)
- [AWS blog: Aurora Serverless v2 scaling to 0](https://aws.amazon.com/blogs/database/introducing-scaling-to-0-capacity-with-amazon-aurora-serverless-v2)
- [Encore: Aurora Serverless v2](https://encore.dev/articles/aurora-serverless-v2)
- [Educative: Aurora Serverless v2](https://www.educative.io/courses/guide-to-aws-databases/aurora-serverless-v2)