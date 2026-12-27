# Draft: tell agents when to use the Shopify Dev MCP tools

Why: in this run, 2 of 5 MCP evals (QS-01, WF-02) made no tool call at all. The agents wrote correct-looking GraphQL from memory and, in QS-01, offered to validate it "if you'd like". The three runs that did call tools passed.

## 1. Opening line of `learn_shopify_api` (and the server's `instructions` field)

Replace the start of the description with:

> Call this tool first whenever the user asks you to write, change or explain Shopify GraphQL, Liquid, Functions or UI extension code, even for a short snippet. It returns the `conversationId` that every other Shopify tool needs. After you write the code, call `validate` (or `validate_theme` for a theme folder) before you answer.

Keep the existing "MANDATORY FIRST STEP" text below it.

## 2. First lines of `validate`

> Run this after you write or edit any Shopify GraphQL operation, Function or UI extension, including when you rewrite an existing file. Do not answer with code you have not validated.

## 3. AI Toolkit page (https://shopify.dev/docs/api/ai-toolkit), "Next steps"

Add a short section after "Next steps":

> **What your agent does with the toolkit.** For code tasks the agent first loads the API it needs with `learn_shopify_api`, searches the docs with `search_docs_chunks`, and checks its code with `validate` or `validate_theme`. If your agent answers without calling these, ask it to "use the Shopify Dev MCP tools".

## 4. List the tools

The page never lists the server's tools, and an agent that read the older README (v1.17.0) gave an incomplete list in P-03. Add a table: `learn_shopify_api`, `search_docs_chunks`, `validate`, `validate_theme`, `feedback`, each with one line on when to call it.
