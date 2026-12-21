# Surface: api

Can an agent call the REST API correctly from new code?

## Read first

The OpenAPI spec, summarized rather than read whole:

```bash
python3 <this skill's folder>/scripts/openapi_summary.py <spec URL or path>
```

Then the API reference pages for the 2 or 3 operations developers call
first, and the authentication and errors pages.

In the changelog, look for new API versions and renamed fields or endpoints;
in the issues, for requests that came back 400, 401 or 429.

## Writing the prompt

The job, not the endpoint: "Refund an order with the Lumen API from a Python
script." Name the API, never the method or path.

## Start

An empty folder for a quickstart, build mode. At least 2 workflows start
from a project: a script on the old API version, or a client with no retries.

## Evaluation criteria

From the reference: the endpoint and method, the auth header, required
fields, idempotency or versioning headers, and handling of the documented
errors. Grade the code; there are no keys, so nothing is called. Accept an
official SDK if the docs offer one.

## Scoring

Check the written code against the spec, not only the criteria:

- Each endpoint and method it calls exists in `openapi_summary.py`'s list.
  An invented endpoint fails the eval.
- The auth header, required fields and version header match the spec.
- Errors it handles are ones the spec documents.

## Turning points

- It never fetched the reference and called an endpoint from memory.
- It fetched the reference but the page needs JavaScript, so it read a nav
  and no operations.
- The reference had no request example, so it guessed the body shape.

## Fixes

A short quick reference at the top of the page runs reach first (the
request, the auth header, how to wait for the result), request examples in
the spec and reference, and error messages that say how to fix the request.

## Runner extras

None.
