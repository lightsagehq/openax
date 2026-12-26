# Draft: put the install commands in the Markdown copy of the CLI install page

Where: `https://docs.stripe.com/cli/install.md` and `https://docs.stripe.com/cli.md`.

Evidence: both Markdown copies describe the install script and npm but show no command; the commands exist only in the HTML. Claude Code, Codex and Copilot receive the Markdown copy (site check).

Replace the paragraph with:

````markdown
## Install the Stripe CLI

Recommended (enables automatic updates):

```sh
curl -fsSL https://cli.stripe.com/install.sh | sh
```

Windows (PowerShell):

```powershell
irm https://cli.stripe.com/install.ps1 | iex
```

With npm (no automatic updates):

```sh
npm install -g @stripe/cli
```

Check it worked: `stripe version`. More options (Homebrew, apt, yum, winget, scoop, Docker): [Stripe CLI readme](https://github.com/stripe/stripe-cli#installation).
````
