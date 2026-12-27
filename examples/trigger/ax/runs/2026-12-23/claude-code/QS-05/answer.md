**1. Log in without a browser**

Use a personal access token. Create one in the Trigger.dev dashboard on any machine with a browser, under Account → Tokens. It starts with `tr_pat_`. Then export it on the server:

```bash
export TRIGGER_ACCESS_TOKEN=tr_pat_xxxxx
```

Setting this variable means you don't need `npx trigger.dev login`. If you'd rather use the login command, it prints a URL. You can open that URL on your laptop and approve it there.

**2. Run dev with `.env.dev`**

```bash
npx trigger.dev@latest dev --env-file .env.dev
```

Add `--project-ref proj_xxx` if your `trigger.config.ts` doesn't set the project. Add `--config <path>` if the config file is in a non-default location.

**3. The `feature-x` branch**

`trigger.dev dev` has no branch option. The dev environment is tied to your user and project, not to a git branch. Check out `feature-x` in git and run the command above.

If you meant a Trigger.dev preview branch, that is a deploy-time feature. Preview branches are made with `deploy`, not `dev`:

```bash
npx trigger.dev@latest deploy --env preview --branch feature-x
```

Two caveats:
- Your app's `TRIGGER_SECRET_KEY` is separate from the CLI token. For dev it's the `tr_dev_...` key, so put it in `.env.dev` for the app that triggers tasks.
- I haven't checked these flags against your installed CLI version. Run `npx trigger.dev@latest dev --help` to confirm that `--env-file` is there.