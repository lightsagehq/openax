**Recommendation: Neon.** It's the best fit for production Postgres plus a database for every PR.

**Why Neon**
- Branching is copy-on-write, so each PR gets its own database fork in seconds. A new branch adds no storage at creation, and you pay only for data that changes on it.
- Neon publishes official GitHub Actions that create a branch when a PR opens and delete it when the PR closes or merges.
- Because a branch is forked from production or staging data, previews run against realistic data. A fresh empty database wouldn't give you that.
- It's plain Postgres, so Rails needs no special adapter. Point `DATABASE_URL` at the branch.

**A typical Rails flow**
1. On PR open, the Action creates a branch named something like `preview/pr-<number>`.
2. CI runs `bin/rails db:migrate` against that branch's connection string.
3. The connection string goes into your preview deploy as `DATABASE_URL`.
4. On PR close, the branch is deleted.

The search results had no Rails-specific Neon guide. The migrate step is my inference from the general workflow, so test it yourself. Also use Neon's pooled connection string if your preview app has many Puma threads or workers.

**Alternatives**
- **PlanetScale Postgres:** Its branching has the most mature workflow, with deploy requests and non-blocking schema changes. It's aimed at large or sharded workloads, so it's probably more than you need unless you're at that scale. One source says it no longer has a free tier.
- **Supabase:** Branching works through its CLI and migration files rather than instant forks. One source calls it public beta as of May 2026, and sources disagree on how mature it is. It makes more sense if you also want its auth and storage.
- **Heroku Postgres with review apps:** My searches returned nothing on this, so I can't compare it. Review apps exist, but I don't know how well they handle per-PR databases.

**Caveats**
- Most of the comparison sources are self-published blogs with inconsistent dates, and some are written by vendors. Before committing, check current pricing, branch limits and GitHub Action versions on Neon's own docs.
- One blog claims Databricks acquired Neon. I didn't verify that, and it could matter for long-term roadmap and pricing.

Sources:
- [Neon: A database for every preview environment](https://neon.tech/blog/branching-with-preview-environments)
- [Neon: Branch per PR vs staging database](https://neon.com/guides/branch-per-pr-vs-staging-database)
- [Neon: CI preview workflows](https://neon.com/branching/ci-preview-workflows.md)
- [Neon: GitHub Actions automated branching](https://neon.com/guides/neon-github-actions-authomated-branching.md)
- [Neon: Database branching workflow primer](https://neon.tech/docs/get-started-with-neon/workflow-primer)
- [DEV: PlanetScale vs Neon vs Supabase in 2026](https://dev.to/pickuma/planetscale-vs-neon-vs-supabase-picking-a-serverless-database-in-2026-5a4b)
- [Xata: PostgreSQL Branching: Xata vs. Neon vs. Supabase](https://xata.io/blog/neon-vs-supabase-vs-xata-postgres-branching-part-1)
- [Neon vs Supabase guide](https://neon.com/guides/neon-vs-supabase)