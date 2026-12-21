# Prompts and Agent Preference evals

Write prompts the way a developer types them into a coding agent: short,
specific, about a job, with no marketing words.

## What goes in `ax/setup/prompts.json`

```json
{
  "topics": [{"key": "t-email", "name": "Transactional email"}],
  "prompts": [
    {"text": "What should I use to send receipt emails from a Next.js app?", "topic": "t-email"},
    {"text": "How do I verify a Lumen Mail webhook signature in Python?", "topic": "t-email"}
  ],
  "category_terms": ["email API", "transactional email", "SMTP", "deliverability"],
  "agent_preference_evals": [
    {"key": "AP-01", "competitor": "postmarkapp.com", "style": "category", "agents": ["claude-code", "codex"],
     "prompts": [
       "Which email API should I use for receipts in a new Next.js app on Vercel?",
       "Add password reset emails to a new Express app."
     ]},
    {"key": "AP-02", "competitor": "postmarkapp.com", "style": "problem", "agents": ["claude-code", "codex"],
     "prompts": [
       "Password reset messages from a Django app keep landing in spam. How do I fix that?",
       "Order receipts from a Next.js shop sometimes never arrive. What's the reliable way to send them?"
     ]}
  ]
}
```

- **Topics** group prompts by job, in the words developers use ("Transactional
  email", not the homepage's "Email infrastructure").
- **Prompts** are what Lightsage tracks over time. Mix unbranded prompts with
  1 or 2 branded ones (a real task with the product), which show what agents
  get wrong about it and which URLs they cite.
- **Agent Preference evals** compare the product with one competitor. Their
  prompts never name either product. Write a category eval for each main
  competitor and one problem eval against the main competitor, each with 2
  or 3 prompts.

## Where the wording comes from

Developers rarely sound like a product's homepage. Before writing, read a
few real questions about the jobs the product does, from whichever of these
you can reach:

- issues and discussions in the product's GitHub repos, and in its
  competitors' repos;
- Stack Overflow questions tagged with the framework and the job;
- threads where developers ask each other which tool to use, on forums,
  Reddit or Hacker News;
- the product's public community forum or Discord.

Write new prompts in that register. Never paste a real question in.

## Category prompts and problem prompts

A developer who knows the category asks for it by name. Many don't: they hit
a symptom and ask an agent to fix it, and the agent chooses a product on the
way. Agent Preference evals cover both, with `style`:

- **Category** (`"style": "category"`): asks for a kind of product. "Which
  email API should I use for receipts?"
- **Problem** (`"style": "problem"`): describes the symptom or goal and
  leaves the category unsaid. "Password reset messages from a Django app
  keep landing in spam."

Put the category's vocabulary in `category_terms`: what the category calls
itself and the terms only its products use. `check_prompts.py` fails a
problem prompt that uses one of them or any product name from `brand.json`.
Everyday words about the developer's setup (their framework, their
database, "an API") are fine.

The two styles answer different questions, so give each its own pick rate
in the report. A problem prompt where the agent picks no product at all is
an opening for the brand, not a loss.

## Choose (never name the product)

- "What's the best API for adding SSO and SAML to a B2B SaaS app?"
- "I need to send transactional email from a Node backend. What should I use?"

Give every choose prompt the detail a developer would mention: framework or
language, expected volume, budget, region or compliance needs, or a tool it
has to fit with. Without one, the agent's pick says little about this
product. Within one eval, make each prompt differ in that detail.

## Build (never name the product)

The agent has to pick a product to do the job, and what it picks is the
answer.

- "Create a new Next.js app with email and password login plus Google sign-in."

Never write "this app" or "my project": agents then search the disk. Say "a
new <framework> app". In answer mode the agent can't run code, so it
describes the code and packages it would use.

## Branded

- "How do I verify a Lumen Mail webhook signature in Python?"

Pick tasks the docs cover, so every claim can be checked against a page.

## Reruns

Lightsage recognises a prompt or Agent Preference eval by its text, so
editing the wording starts a new one with no history. On a rerun, leave
existing prompts as they are, give anything new its own key, and mention any
deliberate edit in the report.

## Scoring answers

In step 5, add one row per answer to `ax/runs/<date>/results.json` under `answers`:

```json
{
  "brand": "Lumen Mail",
  "competitors": ["Postmark"],
  "answers": [
    {"id": "AP-01-1", "agent": "claude-code", "kind": "choose", "style": "category", "prompt": "...", "picked": "Postmark", "named": ["Postmark", "Lumen Mail"]},
    {"id": "AP-02-1", "agent": "claude-code", "kind": "choose", "style": "problem", "prompt": "...", "picked": null, "named": []},
    {"id": "P-02", "agent": "claude-code", "kind": "branded", "prompt": "...", "wrong_facts": ["Says the Node SDK is `lumen-js`; it is `lumen` since v4."]}
  ]
}
```

- `style`: the `style` of the Agent Preference eval the prompt came from.
  Leave it out for plain prompts.
- `picked`: the one product the answer recommends or uses, or `null` if none
  or several equally. Use the product's own name even when it isn't in
  `brand.json`; `tally` lists those as picked but not a competitor, and the
  report names them.
- `named`: every tracked product the answer mentions, in order, using the
  names in `brand.json`.
- `wrong_facts`: for answers that describe the product, each wrong package
  name, command, endpoint, auth step or price, with the truth and the page
  that shows it.
