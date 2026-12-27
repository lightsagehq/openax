# Draft: complete the command table on the CLI introduction page

Page: https://trigger.dev/docs/cli-introduction

Why: the table lists 8 commands (login, init, dev, deploy, whoami, logout, list-profiles, update). The CLI also has `tasks`, `runs`, `env`, `promote`, `projects`, `switch` and `preview archive`, each with its own docs page (listed in https://trigger.dev/docs/llms.txt). In the WF-10 run the agent never found `runs list`/`runs replay`, and in the closed-book answers three of four CLI evals failed because the agent said these commands do not exist.

Replace the table with:

| Command | Description |
| :-- | :-- |
| [login](https://trigger.dev/docs/cli-login-commands) | Login with Trigger.dev so you can perform authenticated actions. |
| [init](https://trigger.dev/docs/cli-init-commands) | Initialize your existing project for development with Trigger.dev. |
| [dev](https://trigger.dev/docs/cli-dev-commands) | Run your Trigger.dev tasks locally. Supports `--branch`, `--env-file` and `TRIGGER_ACCESS_TOKEN`. |
| [deploy](https://trigger.dev/docs/cli-deploy-commands) | Deploy your Trigger.dev project to the cloud. `--dry-run` builds without deploying. |
| [promote](https://trigger.dev/docs/cli-promote-commands) | Make a previously deployed version the current one (rollback). |
| [tasks trigger](https://trigger.dev/docs/cli-tasks-commands) | Trigger a task from the terminal; `--wait` prints its output. |
| [runs](https://trigger.dev/docs/cli-runs-commands) | `list`, `get`, `replay` and `cancel` runs. |
| [env](https://trigger.dev/docs/cli-env-commands) | `list`, `get`, `set` (with `--secret`) and `pull` environment variables. |
| [projects](https://trigger.dev/docs/cli-projects-commands) | List, create, inspect and rename projects. |
| [whoami](https://trigger.dev/docs/cli-whoami-commands) | Display the current logged in user and project details. |
| [logout](https://trigger.dev/docs/cli-logout-commands) | Logout of Trigger.dev. |
| [list-profiles](https://trigger.dev/docs/cli-list-profiles-commands) | List all of your CLI profiles. |
| [switch](https://trigger.dev/docs/cli-switch) | Switch between profiles. |
| [update](https://trigger.dev/docs/cli-update-commands) | Updates all `@trigger.dev/*` packages to match the CLI version. |

Also add this line under the table, so `--help` readers and docs readers get the same list: "Run `npx trigger.dev@latest --help`, or `<command> --help`, for the options of any command."
