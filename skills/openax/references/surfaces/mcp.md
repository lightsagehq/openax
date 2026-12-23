# Surface: mcp

Does an agent pick the right tools on the product's MCP server and call them
with the right arguments?

## Read first

The MCP server's docs page and its tool list. If the server needs no login,
list its tools with the agent's MCP client; otherwise use the docs.

In the changelog, look for renamed, split or new tools and a new server URL;
in the issues, for wrong tools picked, login trouble and access that is too
wide.

## Writing the prompt

A request the server should handle, in the user's words: "Show me last
week's bounced emails in Lumen Mail." Never name a tool.

## Start

The server set up for the agent: add it to the eval's `mcps` with its name,
type and URL. `make_specs.py` writes the MCP config file each run uses from
them. Write each header or
environment value as a reference to a secret, such as
`{"Authorization": "Bearer ${LUMEN_API_KEY}"}`, never the key itself. In
Lightsage the user sets that secret once and every run fills it in.

## Evaluation criteria

From the trace (`tool_call` events): which tools it called, with which
arguments, and that it didn't call tools the docs say not to use for this.

Write at least 2, and at least one on the result, not the call: what the
answer or the project has to show. "Calls list_bounces" passes an agent that
then reads the reply wrong. Add "Reports last week's bounces only, with the
address and reason of each". Never pass a run for saying the server needs
signing in: that run tested nothing on the server.

## Scoring

- Each tool it called (`tool_call` events) exists in the server's tool
  list, with the arguments the tool's schema requires.
- It picked the tool the docs name for this job, not a near neighbour.
- What it told the user matches what the tools returned.
- A run with no `tool_call` event never used the server: it fails, whatever
  it answered. `check_results.py` refuses a pass on this surface without one.

## Turning points

- Two tools have similar descriptions and it picked the wrong one.
- A required argument isn't explained in the tool's description, so it
  guessed it or asked the user.
- It called a tool, got an error it couldn't read, and gave up.

## Fixes

Tool names and descriptions that say when to use each tool and when not to,
argument descriptions with an example value, and error messages that say
what to send instead.

## Runner extras

`mcp_config`. In Docker, the Lightsage CLI takes one server per eval. A remote
one must use HTTP and an `Authorization: Bearer ${NAME}` header, so a remote
server that needs no login can't run there. A local one gets each variable
under its own name, such as `{"LUMEN_API_KEY": "${LUMEN_API_KEY}"}`.

Most servers need a key. Before picking an mcp eval, check the user has each
secret its `mcps` names. If one is missing, don't run the eval: leave it
unpicked, keep it in the bundle, and list it in the report as not run, with
the secret it needs ("not run: needs `LUMEN_API_KEY`"). Never count it as a
pass or a fail.
