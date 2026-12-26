## Deploying Trigger.dev tasks from GitHub Actions

### 1. Create a deploy key
In the Trigger.dev dashboard, open the target environment's **API keys** page and create a **Deploy only** key. Make one per environment (prod and staging). The docs prefer these over Personal Access Tokens because they aren't tied to a person and don't expire on a set date.

### 2. Add it as a GitHub secret
In your repo, go to Settings → Secrets and variables → Actions. Add `TRIGGER_ACCESS_TOKEN` for prod. Add `TRIGGER_STAGING_ACCESS_TOKEN` if you also deploy staging.

### 3. Add the workflow

**Production, deploying on every push to `main`** (`.github/workflows/release-trigger-prod.yml`):

```yaml
name: Deploy to Trigger.dev (prod)

on:
  push:
    branches:
      - main

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Use Node.js 24.x
        uses: actions/setup-node@v4
        with:
          node-version: "24.x"

      - name: Install dependencies
        run: npm install

      - name: 🚀 Deploy Trigger.dev
        env:
          TRIGGER_ACCESS_TOKEN: ${{ secrets.TRIGGER_ACCESS_TOKEN }}
        run: |
          npx trigger.dev@latest deploy --env prod --external-id ${{ github.sha }}
```

**Staging, triggered manually.** Use the same file, but change these parts:
- Set `on: workflow_dispatch:`.
- Use `secrets.TRIGGER_STAGING_ACCESS_TOKEN`.
- Pass `--env staging`.

### Things to watch out for

- **Pin versions.** The `trigger.dev` CLI version must match your `@trigger.dev/*` packages, or the deploy fails. `npx trigger.dev@latest` can drift out of sync. Instead, put `trigger.dev` in `devDependencies` at an exact version, add a `deploy:trigger-prod` script to `package.json`, and call it with `npm run`. Use the same version locally.
- **`--external-id`.** This tags the deployment with the commit SHA. Set `TRIGGER_EXTERNAL_DEPLOYMENT_ID` to the same SHA in your app's runtime so runs are pinned to the matching deployment.
- **Re-runs are skipped.** A deploy for an already-deployed commit does nothing. If you changed a synced environment variable, push an empty commit or add `--force`.
- **Don't use `paths:` filters.** Commits that skip the workflow produce no deployment with that SHA, which breaks the pinning above.
- **Preview branches.** For PR deployments, use `github.event.pull_request.head.sha` instead of `github.sha`. Include `closed` in the `pull_request` event types so previews get archived.

Sources:
- https://trigger.dev/docs/github-actions