# PW7 cost per endpoint evidence

Date: 2026-12-13

`observability/endpoint_cost.py` converts CPU milliseconds to CPU hours with
3,600,000 milliseconds per hour. Cost is CPU hours multiplied by an explicit
price per CPU hour. Cost per thousand requests is cost divided by request
count, multiplied by one thousand.

`normalise_endpoint` drops query strings and fragments, replaces UUIDs with
`:uuid`, long hexadecimal values with `:hash` and numeric path segments with
`:id`, and caps the result at 200 characters. `EndpointCostTable` merges
requests and CPU milliseconds by normalised endpoint. When the table is full it
collapses the endpoint with the smallest CPU total into `other`.

`endpoint_cost_event` emits endpoint rows, totals and assumptions. It carries no
query strings or identifier values.

The `endpoint-cost` drill checks a known CPU hour and price, endpoint merging,
cardinality collapse, UUID and hash placeholders, request accounting through
`RequestAccount`, event shape, invalid inputs and reset. It passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.6`.
