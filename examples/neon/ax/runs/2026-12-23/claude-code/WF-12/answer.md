I can't make these changes yet, because the Neon CLI isn't signed in. It's installed (v9.22.5), but this environment has no stored credentials and no `NEON_API_KEY`. It also has no browser for `neon login`.

To fix that:
1. Create an API key at https://console.neon.tech/app/settings/api-keys.
2. Set it as `NEON_API_KEY` in this environment. Or save it from your own terminal with `echo "$KEY" | neon profile create DEFAULT --api-key -`. Please don't paste the key into chat.

Once I'm authenticated, I'll do the following on the `dev` branch:
- Create the `reports` database.
- Create the `analytics` role with `LOGIN`. It will get `CONNECT` on `reports`, `USAGE` on the schema, and `SELECT` on current and future tables, with no write privileges.

Tell me the project name or ID if you have more than one project. Also say whether you want `analytics` to have a password, since Neon generates one when the role is created.