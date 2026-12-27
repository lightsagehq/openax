I couldn't replay the run. This environment has no Trigger.dev credentials.

- `npx trigger whoami` fails with "You must login first".
- No `TRIGGER_SECRET_KEY`, access token or other Trigger-related environment variables are set.
- The project config (`trigger.config.ts`, project `proj_demo123`) and the `send-email` task in `trigger/send-email.ts` are present.

I didn't run `trigger.dev login`. It opens an interactive browser flow tied to your account, so I left it for you.

You can unblock this in either of two ways:
1. Run `npx trigger.dev login` yourself, then tell me. I'll list the failed `send-email` runs in prod and replay the latest.
2. Give me a production secret key (`tr_prod_...`) as `TRIGGER_SECRET_KEY` in the environment. I'd then use the API to list failed runs and replay the latest one. The key would go in an env var, not a file.

Replaying a failed `send-email` run will probably send an email again, so I'll tell you which run I picked before replaying it.