# 0072 — Cost per endpoint method and assumptions

## Context

PW7 adds cost per endpoint. The SDK already measures CPU milliseconds per
request. The cloud owns instance prices. The SDK must provide deterministic
arithmetic and stated assumptions without claiming that a local price is a
bill. Endpoint names can contain identifiers and query strings, so aggregation
must be bounded and sanitised.

## Decision

`strelton.observability.endpoint_cost` converts CPU milliseconds to CPU hours
with 3,600,000 milliseconds per hour. Cost is CPU hours multiplied by an
explicit price per CPU hour. Cost per thousand requests is cost divided by
request count, multiplied by one thousand. Zero requests produce zero cost per
thousand.

`normalise_endpoint` drops the query string and fragment, replaces UUIDs with
`:uuid`, long hexadecimal values with `:hash` and numeric path segments with
`:id`, and caps the result at 200 characters. `EndpointCostTable` merges
requests and CPU milliseconds by the normalised endpoint. When the table is
full, it collapses the endpoint with the smallest CPU total into `other`.

Every summary carries the price, currency, milliseconds per hour, requests per
unit and endpoint rows. `endpoint_cost_event` emits the same values with no
query strings or identifiers.

## Consequences

- The arithmetic is deterministic and drillable against known inputs.
- Endpoint cardinality is bounded before emission.
- Query strings and identifier values do not reach cost aggregates.
- The SDK does not invent instance prices; callers supply them and the
  assumptions travel with the result.
- The cloud join with real instance price data remains a cloud request.
