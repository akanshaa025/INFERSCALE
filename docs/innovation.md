# Innovation: Routing Explanation Headers

## 1. Question
Can the gateway make its worker-routing decisions more transparent to API users?

## 2. Baseline
The gateway already routed requests to workers and returned the `X-Routed-To` response header. However, this only identified the selected worker; it did not explain why that worker was selected.

## 3. Implementation
Added an `X-Route-Reason` response header to successful worker-routed streaming responses.

The header explains the configured routing policy:
- Round-robin: `next worker in rotation`
- Least-connections: `lowest active connections`

## 4. Test Method
Sent streaming chat-completion requests through the gateway using both routing policies. Checked the response headers and verified that the routing explanation matched the configured policy.

## 5. Result
Both policies returned the expected routing explanation:
- Round-robin returned `next worker in rotation`.
- Least-connections returned `lowest active connections`.

The requests streamed successfully and included the existing `X-Routed-To` header.

## 6. What I Learned
This feature improves transparency by helping API users understand the gateway's routing decisions without needing to inspect its internal logs. It also demonstrates how response headers can expose useful operational information.
