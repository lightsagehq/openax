**My pick: Neon, or Supabase if you want auth and storage included.** Both work with Drizzle, and either one handles a few thousand users.

**Neon**
- It's just Postgres, and it's the usual choice for Next.js on Vercel. Vercel's own Postgres product is built on Neon.
- It scales to zero, has database branching (handy for preview deploys), and has a serverless driver that suits edge and serverless functions. Drizzle's docs cover it with the `neon-http` driver.
- The paid Launch plan reportedly has no monthly minimum, so you pay for what you use.
- Setup is slightly fiddly: use the pooled connection string for the app and the unpooled one for Drizzle Kit migrations.

**Supabase**
- It's Postgres plus auth, storage, realtime and row-level security. If you'd otherwise add Auth.js, Clerk or S3 yourself, it can save real work.
- The Pro plan starts at $25/month.
- With Drizzle, use the `postgres.js` driver. If you go through the transaction pooler, **disable prepared statements** (`prepare: false`). Use the Session pooler if your network is IPv4-only.
- The tradeoff is that you're adopting a platform. If you only want a database, you'd be paying for and learning things you won't use.

**Others**
- Railway, PlanetScale Postgres and Prisma Postgres exist, but the search results were thin. I'd only look at them if you have a specific reason.

**How I'd decide**
- Deploying on Vercel, with your own auth or something like Clerk: **Neon**.
- Wanting auth, file storage and a dashboard from one vendor: **Supabase**.
- Because Drizzle talks to standard Postgres, switching later is mostly a connection-string change. Migration posts mention only the prepared-statements issue as a snag. So this choice is easy to reverse.

**Caveats**
- Most of the comparisons I found were written by the vendors, so I didn't rely on their pricing claims. Check the current numbers on each pricing page.
- I saw a claim that Neon's storage prices dropped sharply, and another that Databricks acquired Neon. I couldn't verify either.
- I found no Vercel-specific pricing figures.

Sources:
- [Neon vs Supabase (Neon)](https://neon.com/guides/neon-vs-supabase)
- [Neon Launch vs Supabase Pro (Neon)](https://neon.com/guides/neon-launch-plan-vs-supabase-pro-plan)
- [Neon vs Supabase (Bytebase)](https://www.bytebase.com/blog/neon-vs-supabase/)
- [Supabase vs Neon vs Railway for SaaS (DEV)](https://dev.to/ilshadyx/supabase-vs-neon-vs-railway-2026-which-postgresql-for-saas-3h7a)
- [Drizzle with Neon](https://orm.drizzle.team/docs/quick-postgresql/neon)
- [Connecting Supabase with Drizzle](https://supabase.com/docs/guides/database/drizzle)
- [Drizzle with Supabase (Drizzle docs)](https://orm.drizzle.team/docs/tutorials/drizzle-with-supabase)
- [Neon's Drizzle guide](https://neon.com/docs/guides/drizzle)
- [Migrating from Neon to Supabase with Drizzle (DEV)](https://dev.to/blackie360/migrating-from-neon-to-supabase-postgres-drizzle-in-production-4ekh)