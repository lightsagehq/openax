The easiest setup depends on where your Postgres runs.

## Option 1: Managed branching (least work)
Neon, Supabase, Xata and Databricks Lakebase all create a copy-on-write branch of your database in seconds. A branch only uses extra storage for the data it changes.

The workflow is the same on each:
1. When the PR opens, CI creates a branch named after the PR (`pr-123`). It uses the provider's CLI, API or GitHub Action.
2. Your migrations and tests run against that branch's connection string.
3. When the PR closes, CI deletes the branch.

If you're already on one of these providers, use it. Neon's branching is built for CI and is probably the simplest.

## Option 2: Self-hosted Postgres, template databases
Plain Postgres can do this with `CREATE DATABASE ... TEMPLATE`:

```sql
-- once: build a template with migrations applied
CREATE DATABASE app_template;   -- run migrations against it

-- per PR
CREATE DATABASE app_pr_123 TEMPLATE app_template;

-- on PR close
DROP DATABASE app_pr_123;
```

In GitHub Actions, create the database in the job, run the tests, then drop it in an `if: always()` step. Also drop it from a `pull_request: closed` workflow.

Caveats:
- **No other sessions can be connected to the template while it's being cloned.** Parallel CI jobs can collide, so don't connect to the template except to rebuild it.
- **It's a full physical copy, not copy-on-write.** That's fine for small databases. With big data, each PR adds that much storage and disk I/O.
- **The copy strategy is configurable.** Postgres 15+ has a `STRATEGY` option (`WAL_LOG` or `FILE_COPY`). Check the docs for your version before tuning it.

If you need copy-on-write on your own hardware, DBLab from Postgres.ai does thin clones. It's more to operate.

## Option 3: Test-only isolation
If you only need isolation between test runs, not a long-lived preview database, a throwaway Postgres container per CI job is simpler. GitHub Actions `services:` or Testcontainers both work. Run migrations and seed data at the start of each job. This works well when the test data is small.

## Recommendation
- **Small database or test-only:** use a service container (Option 3) or the template approach (Option 2).
- **Large or production-like data, or you want preview environments:** use managed branching (Option 1).
- **Real production data:** mask PII before it reaches PR databases.

Whichever you pick, delete the database when the PR closes. Also add a scheduled cleanup for abandoned ones.

I mostly found vendor material, so the Neon, Xata, Databricks and ClickHouse claims are their own descriptions of their products. I didn't confirm the `STRATEGY` default for each Postgres version.

Sources:
- [ClickHouse: safe Postgres copies for preview databases](https://clickhouse.com/resources/engineering/safe-postgres-copies-preview-databases-ai-coding-agents)
- [Encore: preview database per pull request](https://encore.dev/articles/preview-database-per-pull-request)
- [Neon: branching workflows](https://neon.com/use-cases/branching-workflows)
- [Neon FAQ: automatic database creation in CI](https://neon.com/faqs/best-postgres-platforms-automatic-database-creation-ci-pipeline)
- [Databricks: Lakebase branching CI/CD, lessons from 100 PR databases](https://databricks.com/blog/lakebase-branching-cicd-lessons-100-pr-databases)
- [Xata: CI/CD use case](https://xata.io/use-cases/ci-cd)
- [Supabase: preview database per PR](https://supabase.com/kb/faqs/branching/preview-database-per-pr)
- [Appwrite: PostgreSQL branches](https://appwrite.io/docs/products/databases/postgresql/branches)
- [Postgres.ai: full-stack preview environments with DBLab](https://postgres.ai/blog/20250724-full-stack-preview-environments-with-dblab)
- [PostgreSQL docs: CREATE DATABASE (v17)](https://www.postgresql.org/docs/17/sql-createdatabase.html)
- [PostgreSQL docs: CREATE DATABASE (v18)](https://postgresql.org/docs/18/sql-createdatabase.html)