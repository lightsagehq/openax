I couldn't run the task, because the Trigger.dev CLI isn't logged in on this machine. It has no stored credentials, and the environment has no Trigger.dev API key either.

The command I ran was:

```
npx trigger.dev tasks trigger hello-world --payload '{"name":"Ada"}' --wait
```

It started a browser login flow and stopped with "Authorization pending". The login needs you to approve it in a browser, so I can't finish it from here. This is the login link:

https://cloud.trigger.dev/account/authorization-code/<code>

The code is probably single-use and short-lived, and the process that created it has already exited. Run `npx trigger.dev login` yourself to get a fresh one. After you've logged in, tell me and I'll re-run the trigger command. The `--wait` flag makes it print the run's output.

The task, `trigger/hello-world.ts`, should return `{ "greeting": "Hello, Ada" }`. I haven't run it, so that's from reading the code.

The task will run in the dev environment by default. Dev runs normally need `npx trigger.dev dev` running in another terminal to execute them. If the run sits queued, that's the likely reason. Alternatively, you can add `--env prod` if the task is deployed.