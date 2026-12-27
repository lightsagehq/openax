# Draft: show `--branch` and API-key auth together on the dev command page

Page: https://trigger.dev/docs/cli-dev-commands

Why: in the QS-05 run the agent said `trigger dev` has no branch option and moved `--branch` to `deploy`. The page documents `--branch` only in the options list, and the API-key section says nothing about branches except a one-line note.

Add after "Authenticating with an API key":

```bash
# A dev branch, an env file and API-key auth in one command
TRIGGER_ACCESS_TOKEN=tr_dev_... npx trigger.dev@latest dev --branch feature-x --env-file .env.dev
```

- A key used with `--branch` must have no restrictions.
- Dev branches keep parallel local sessions apart. See https://trigger.dev/docs/deployment/dev-branches.
- A preview branch is a different thing and is made by `deploy --env preview`.
