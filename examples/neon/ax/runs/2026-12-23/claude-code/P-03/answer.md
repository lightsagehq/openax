The setup has three parts. A Postgres service container runs for the whole job, a small script creates and drops databases on that server, and cleanup is wired to run even when tests fail. The searches confirmed the service-container setup and the `DROP DATABASE ... FORCE` behavior. I didn't find a source for the per-test create/drop pattern, so that part comes from general practice and you should test it in your project.

## 1. Service container in the workflow

```yaml
name: ci
on: [push, pull_request]

jobs:
  integration:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:17
        env:
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U postgres"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 10
    env:
      PGHOST: localhost
      PGPORT: 5432
      PGUSER: postgres
      PGPASSWORD: postgres
    steps:
      - uses: actions/checkout@v4
      - name: Create test database
        run: |
          DB="test_${GITHUB_RUN_ID}_${GITHUB_RUN_ATTEMPT}"
          echo "TEST_DB=$DB" >> "$GITHUB_ENV"
          createdb "$DB"
          echo "DATABASE_URL=postgres://postgres:postgres@localhost:5432/$DB" >> "$GITHUB_ENV"
      - name: Migrate and test
        run: |
          ./scripts/migrate.sh
          ./scripts/run-tests.sh
      - name: Drop test database
        if: always()
        run: dropdb --if-exists --force "$TEST_DB"
```

- **Unique name:** Including the run ID and attempt keeps matrix jobs and re-runs from colliding. Add a matrix variable to the name if several shards share one server.
- **`if: always()`:** This makes the drop step run after failures. It won't run if the job is cancelled hard or the runner dies.
- **Teardown on a hosted runner:** The service container is destroyed when the job ends, so the drop step mostly matters for self-hosted runners or a shared database server.
- **`--force`:** `dropdb --force` and `DROP DATABASE ... WITH (FORCE)` need Postgres 13 or later. FORCE tries to terminate open connections. It fails if prepared transactions, active logical replication slots or subscriptions exist. You need permission to terminate those backends, and `DROP DATABASE` can't run inside a transaction block.

## 2. One database per test or per test file

If you want isolation per test rather than per job, do it in the test framework. A fixture or hook creates a database from a pre-migrated template, hands the test a connection string, and drops the database afterward.

```bash
# scripts/db.sh
set -euo pipefail
case "$1" in
  template)  # run once, after migrations
    createdb tpl_app
    DATABASE_URL="postgres:///tpl_app" ./scripts/migrate.sh ;;
  create)    createdb -T tpl_app "$2" ;;
  drop)      dropdb --if-exists --force "$2" ;;
esac
```

Migrate once into `tpl_app`, then clone it for each test with `createdb -T tpl_app test_<random>`. Cloning a template is much faster than re-running migrations. The template must have no active connections while it's being copied, so disconnect after migrating. Also run the tests serially or give each worker its own database name, because two clones can't be made from the template at the same moment.

The same thing in a pytest fixture:

```python
import uuid, psycopg

@pytest.fixture
def db():
    name = f"test_{uuid.uuid4().hex[:12]}"
    admin = psycopg.connect("postgres://postgres:postgres@localhost/postgres", autocommit=True)
    admin.execute(f'CREATE DATABASE "{name}" TEMPLATE tpl_app')
    yield f"postgres://postgres:postgres@localhost/{name}"
    admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
    admin.close()
```

## Alternatives

- **Transaction rollback per test:** This is the cheapest option. It breaks for code that opens its own connections or commits.
- **Hosted ephemeral databases:** Prisma describes giving each CI task a fresh isolated database and applying migrations and seed data before testing. This avoids running a container.

Sources:
- [GitHub Docs: Creating PostgreSQL service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers)
- [PostgreSQL docs: DROP DATABASE](https://www.postgresql.org/docs/current/static/sql-dropdatabase.html)
- [Prisma: CI integration test database](https://www.prisma.io/postgres/ci-integration-test-database)
- [OneUptime: How to Set Up Database Testing in GitHub Actions](https://oneuptime.com/blog/post/2025-12-20-database-testing-github-actions/markdown)