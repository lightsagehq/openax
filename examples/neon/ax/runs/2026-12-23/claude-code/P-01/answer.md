**Use Neon through the Vercel Marketplace.** It's the best fit for "cheap when idle."

**Why Neon**
- **It scales to zero.** Compute suspends after about 5 minutes idle. A cold start takes a few hundred milliseconds. You pay for compute only while it runs.
- **No monthly minimum.** The Free and Launch plans are usage-based, so an idle app costs close to nothing.
- **It's built into Vercel.** You add it from the Marketplace in the Vercel dashboard. Billing and provisioning go through Vercel, and env vars are injected for you. Neon also replaced Vercel Postgres.
- **Branching.** You can get a database branch per preview deployment.

**Alternatives**
- **Supabase:** The free tier gives 500 MB and 2 projects, but free projects pause after a week of inactivity and need manual waking. Paid plans start at $25/month and don't pause. It's a good choice if you also want auth, storage, and realtime. If you only need a database, it costs more than Neon when idle.
- **PlanetScale Postgres:** There's no free tier. The cheapest option is about $5/month, and it never sleeps. That's predictable, but it isn't "free when idle".

**Tips for Next.js on Vercel**
- Use Neon's **pooled connection string** (the `-pooler` host), or the `@neondatabase/serverless` driver. Serverless functions can otherwise exhaust connections.
- Handle the cold start by setting a sensible connection timeout and retry. The first request after idle will be slower.
- Free-tier limits are for hobby use. Move to Launch once real users depend on the app.

**Caveat:** The sources disagree on Neon's exact free-tier numbers. Neon's FAQ says 100 projects, 1 GB storage, and 100 CU-hours per project. Other pages say 10 projects, 50 CU-hours, or 512 MB. Check the live pricing page before you depend on a specific limit. Several of my sources are vendor-authored, and Neon and Prisma are both selling something.

Sources:
- [Neon Pricing](https://neon.com/pricing)
- [Neon: managed Postgres free tier FAQ](https://neon.com/faqs/managed-postgres-databases-free-tier)
- [Neon: new usage-based pricing](https://neon.com/blog/new-usage-based-pricing)
- [Neon: Postgres services with no minimum charge](https://neon.com/faqs/postgres-services-no-minimum-charge)
- [Vercel changelog: Neon on Vercel Marketplace](https://vercel.com/changelog/neon-now-available-on-vercel-marketplace)
- [Neon: Vercel Postgres transition guide](https://neon.tech/docs/guides/vercel-postgres-transition-guide)
- [Neon vs Supabase free plan](https://neon.com/guides/neon-vs-supabase-free-plan)
- [Supabase Pricing](https://supabase.com/pricing)
- [Prisma: Serverless Postgres](https://www.prisma.io/blog/serverless-postgres)