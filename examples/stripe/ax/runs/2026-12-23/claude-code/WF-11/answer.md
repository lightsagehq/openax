I changed the `stripe listen` step in `.github/workflows/webhooks.yml`, but I couldn't see the failing run's log, so I don't know the actual cause. I haven't run the workflow, so the fix is untested.

The step had three weak points, and the new version addresses each:
- **API key:** the key now goes in explicitly with `--api-key "$STRIPE_API_KEY"`. Before, the CLI had to pick it up from the environment.
- **Startup wait:** the fixed `sleep 5` is gone. The step now polls `stripe.log` for up to 30 seconds until the CLI prints "Ready!".
- **Failure output:** the step prints the CLI's output and fails with a clear message if the listener never starts. Before, you got an opaque error from `npm test`.

Two other things could be the real cause:
- **Secret:** the `STRIPE_TEST_KEY` secret may be missing or empty. It also isn't available to runs from forked PRs.
- **Missing code:** the repo has no `test/run.js`, and nothing starts a server on port 4242. `npm test` would fail on that even once `stripe listen` works.

If it still fails, paste the log from the "Run stripe listen" step and I'll look at it.