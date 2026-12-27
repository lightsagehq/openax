Give each CI run, and ideally each test worker, its own database. There are three ways to do it, listed from least to most effort.

## 1. One Postgres per job (simplest)
If your CI runs each job in its own runner, start Postgres as a service container or with Testcontainers in that job. Concurrent runs can't collide because they never share a server. This is usually enough when the collisions come from several pipelines or PRs hitting one shared DB.

```yaml
# GitHub Actions
services:
  postgres:
    image: postgres:16
    env: { POSTGRES_PASSWORD: postgres }
    ports: ["5432:5432"]
    options: >-
      --health-cmd pg_isready --health-interval 5s --health-retries 10
```

If you must keep a shared server, use a unique database name per run. For example, `test_${CI_RUN_ID}_${WORKER_ID}`, dropped in an `always()` cleanup step.

## 2. Migrate once, clone per worker or per test file
If tests in the same run also interfere with each other, for example when they run in parallel, use a template database.

1. In global setup, create a database and run your migrations on it once. This is your template.
2. For each worker, test file or test, run:
   ```sql
   CREATE DATABASE test_abc123 TEMPLATE app_template;
   ```
3. Point that worker's connection string at the clone. Drop the clone when the test or worker finishes.

Cloning usually takes tens of milliseconds. That's much faster than re-running migrations for every test. A few caveats:

- **No open connections on the template.** `CREATE DATABASE ... TEMPLATE` fails if any other session is connected to it. Close your migration connection before cloning.
- **Postgres 15+:** `STRATEGY=FILE_COPY` can avoid the I/O spike when cloning a large template. Benchmark it on your own setup, because it can be slower in some environments.
- **Very large suites:** Cloning per test can still add up over thousands of tests. Cloning per worker or per file, or putting the data directory on tmpfs, helps.

Libraries already do this:
- **Go:** pgtestdb, pgdbtemplate, and IntegreSQL (language-agnostic, runs as a service).
- **Node (Vitest/Jest):** a `globalSetup` that migrates the template, plus a per-file helper that clones it.
- **Python:** the same pattern works as a session-scoped fixture that creates the template and a function- or module-scoped fixture that clones it.

## 3. Transaction rollback per test (cheapest, with limits)
Wrap each test in a transaction or savepoint and roll it back at the end. It's very fast. It breaks down if the code under test commits its own transactions, uses multiple connections, or runs in separate processes. It also doesn't stop two parallel runs from sharing a server, so combine it with option 1 or 2.

## Recommendation
- Cross-run collisions only: option 1.
- Parallel tests within a run also collide: option 1 plus option 2, cloning per worker or per file.
- Add transaction rollback only if you want more speed and your tests allow it.

Also avoid hardcoded table-wide cleanup like `TRUNCATE` in shared setup. It's the usual cause of tests stepping on each other.

I can sketch the setup for your stack if you tell me the language, test runner and CI system.

Sources:
- [Mergify: Postgres database per test with SQLAlchemy](https://mergify.com/blog/postgres-database-per-test-sqlalchemy)
- [Encore: Node.js integration tests with Postgres](https://encore.dev/articles/nodejs-integration-tests-postgres)
- [Encore: Go integration tests with Postgres](https://encore.dev/articles/go-integration-tests-postgres)
- [IntegreSQL (GitHub)](https://www.github.com/allaboutapps/integresql)
- [pgtestdb (GitHub)](https://www.Github.com/peterldowns/pgtestdb)
- [Prisma: CI integration test database](https://www.prisma.io/postgres/ci-integration-test-database)
- [PostgreSQL docs: template databases](https://postgresql.org/docs/current/manage-ag-templatedbs.html)
- [Brandur: pgtestdb](https://brandur.org/fragments/pgtestdb)
- [BoringSQL: instant database clones](https://boringsql.com/posts/instant-database-clones/)