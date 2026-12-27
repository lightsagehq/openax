# Authenticating the Neon CLI in CI

Use an API key instead of `neonctl auth`, which needs a browser. The CLI reads the key from the `NEON_API_KEY` environment variable, so no login step is needed.

## 1. Create an API key
- Create one in the Neon Console under Account settings → API keys. You can also run `neonctl api-keys create` from a machine that's already authenticated.
- The key is shown only once, so copy it right away.
- Neon can also issue project-scoped keys, which are a better fit for CI if the job only touches one project.

## 2. Store it as a CI secret
Add it to your CI provider's secret store, for example GitHub Actions secrets or GitLab CI variables (masked). Don't commit it.

## 3. Expose it as `NEON_API_KEY`

```yaml
# GitHub Actions example
- name: List Neon branches
  env:
    NEON_API_KEY: ${{ secrets.NEON_API_KEY }}
  run: npx neonctl branches list --project-id <your-project-id>
```

For a generic shell runner:

```bash
export NEON_API_KEY="$NEON_API_KEY_SECRET"
neonctl projects list
```

## Auth precedence
The CLI checks these in order:
1. The `--api-key` flag
2. The `NEON_API_KEY` environment variable
3. The credentials file saved by `neonctl auth`
4. Browser login, which will hang or fail in CI

Prefer the env var over `--api-key`. A key passed as a flag can show up in process listings and logs.

## Tips
- Some doc pages call the command `neon` and others `neonctl`. Check which binary your install provides.
- Pass `--project-id` explicitly, or set it in your pipeline, since there's no local context file in CI.
- To rotate a key, create the new one, update the secret, then revoke the old one. Revocation takes effect immediately, so check the key ID with `neonctl api-keys list` first.

Sources:
- [Neon CLI — Install and connect](https://neon.com/docs/cli/install)
- [Neon CLI — auth](https://neon.com/docs/cli/auth.md)
- [Neon CLI — api-keys](https://neon.com/docs/cli/api-keys)
- [Neon API Reference — API Keys](https://neon.com/docs/reference/api/api-keys)
- [neonctl on GitHub](https://github.com/neondatabase/neonctl)