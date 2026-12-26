**Short answer: use Neon.** Pick Aurora Serverless v2 if you're already on AWS and can live with a slow first request.

## Neon (my default pick)
- It scales to zero natively. Compute suspends after idle and wakes on the first connection, typically in a few hundred milliseconds (per Neon's own docs).
- Paid plans have no monthly minimum, so an idle app costs you only storage. Neon lists Launch compute at about $0.106 per CU-hour and storage at $0.35 per GB-month.
- The Free plan scales to zero with a fixed 5-minute timeout, so it works for prototypes and staging. Free-plan storage limits differ between sources, so check Neon's limits page.
- Branching is handy for per-PR or per-tenant test databases.
- Neon is now part of Databricks. Pricing has dropped since then, but expect product changes over time.

## Aurora Serverless v2
- It can now scale to 0 ACU. Sources disagree on this, and the vendor-authored Neon post is older, so confirm it in the AWS docs.
- Resuming takes about 15 seconds, and over 30 seconds after a pause longer than 24 hours. That is a poor first-request experience for B2B users.
- It makes sense if you need VPC integration, compliance requirements or other AWS services.

## Supabase
- It is a good fit if you want auth, storage and APIs bundled with the database.
- It isn't true scale-to-zero. Paid projects run on always-on instances, and free projects pause after a week of inactivity.

## Things to check
- **Cold starts:** a few hundred milliseconds is fine for most B2B apps. If your first request is latency-sensitive, a Launch-plan setting lets you disable scale-to-zero, but then you pay for compute while idle.
- **Connections:** use Neon's pooled connection string if you're on serverless functions.
- **Pricing:** I didn't reach primary pricing pages for Aurora or Supabase, so verify their numbers before committing.

Sources:
- [Neon Pricing Plans](https://neon.com/pricing)
- [Neon pricing since Databricks acquisition](https://neon.com/faqs/neon-pricing-since-databricks-acquisition)
- [Neon free plan docs](https://neon.com/docs/introduction/free-plan)
- [Neon vs Supabase](https://neon.com/guides/neon-vs-supabase)
- [Neon: Postgres autoscaling, Aurora Serverless v2 vs Neon](https://neon.tech/blog/postgres-autoscaling-aurora-serverless-v2-vs-neon)
- [Prisma: Serverless Postgres, how to choose a provider](https://blog.prisma.io/blog/serverless-postgres)
- [Bytebase: PostgreSQL hosting options in 2026](https://www.bytebase.com/blog/postgres-hosting-options-pricing-comparison.md)
- [Encore: Neon alternatives](https://encore.dev/articles/neon-alternatives)
- [DEV: Neon vs Supabase in 2026](https://dev.to/pickuma/neon-vs-supabase-in-2026-which-serverless-postgres-should-you-pick-44ne)