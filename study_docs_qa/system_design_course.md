# System Design Course — Q&A

Fast-reference notes for Hayk Simonyan's *System Design Course* (freeCodeCamp.org).
**Single-server request path → SQL vs NoSQL → vertical vs horizontal scaling → load balancing and health checks → single points of failure → circuit breaker → API styles, versioning, and caching → HTTP, WebSockets, AMQP, gRPC → TCP vs UDP → REST resources and status codes → GraphQL schema and errors → authentication methods → authorization models → API security controls → interview method and estimates → cache-aside, CDN, replication, sharding → CAP and consistency → queues, idempotency, unique IDs → rate-limiter algorithms → observability.**

---

## Part 1 — Foundations

### Single-server request path

**Question: What does a single-server setup contain, and when is it enough?**
One machine runs the app, API, database, and cache. Use it for a small user base.

**Question: How does a client reach a server by domain name?**
**DNS** (Domain Name System) maps the domain to an IP. The client then sends HTTP to that IP and receives HTML or JSON.

```mermaid
flowchart LR
  Client[Browser or mobile app] --> DNS[DNS]
  DNS -->|IP address| Client
  Client -->|HTTP request| Server[Single server]
  Server -->|HTML or JSON| Client
  Server --> DB[(Database)]
```

**Question: When do you split the web tier from the data tier?**
When traffic grows, run request handling and persistence on separate servers so each tier scales independently.

### Databases

**Question: What is a relational database, and what do ACID transactions guarantee?**
A **relational database** stores tables, is queried with **SQL**, and uses **joins** on a shared key. A **transaction** is one unit: **atomicity** commits all or none, **consistency** keeps valid state, **isolation** separates concurrent work, and **durability** keeps committed data after a crash.

**Question: What are the four common NoSQL families?**
**Document stores** (MongoDB) keep JSON-like records, **wide-column stores** (Cassandra) use dynamic columns for heavy writes, **key-value stores** (Redis) map keys to values in memory, and **graph databases** (Neo4j) store entities and relationships as nodes and edges.

**Question: When should you choose SQL, and when NoSQL?**
Choose SQL for structured relationships and strong consistency, such as orders or payments. Choose NoSQL for flexible records, very low latency, or huge volumes.

### Scaling

**Question: How do vertical and horizontal scaling differ?**
**Vertical scaling** adds CPU or RAM to one machine, which remains one failure domain. **Horizontal scaling** adds servers behind a **load balancer**, so remaining servers keep serving after one fails.

```mermaid
flowchart TB
  Clients[Clients] --> LB[Load balancer]
  LB --> S1[App server 1]
  LB --> S2[App server 2]
  LB --> S3[App server 3]
  S1 --> DB[(Database)]
  S2 --> DB
  S3 --> DB
```

### Load balancing

**Question: What does a load balancer do?**
It forwards each request to a healthy backend, spreads load, and lets you add servers without changing the client address.

**Question: Which load-balancing algorithms should you know?**
- **Round robin:** rotate in order when servers have similar capacity.
- **Least connections:** pick the fewest active connections when session lengths vary.
- **Least response time:** prefer low latency and few connections.
- **IP hash:** keep one client on one server when that server holds session state.
- **Weighted variants:** stronger servers get more traffic.
- **Geographic routing:** send the client to the nearest region.
- **Consistent hashing:** map a key to the next server on a hash ring; membership changes remap only a fraction of keys.

**Question: How does a load balancer know a server is down, and what kinds exist?**
Periodic **health checks** remove a failed server until a later check succeeds. They are software (NGINX, HAProxy), hardware (F5), or cloud services.

### Single point of failure

**Question: What is a single point of failure, and how do you remove one?**
A **single point of failure** (SPOF) is any component whose failure takes the system down, such as one database or one load balancer. Remove it with redundancy, health checks, **self-healing** replacement, and database replicas with failover.

### Circuit breaker

**Question: What is a circuit breaker, and why does it matter in system design?**
A **circuit breaker** sits in front of a remote call and stops sending traffic to a dependency after repeated failures or timeouts. It fails fast, frees threads and connections, and keeps one slow service from cascading through the rest of the system.

**Question: What are the three circuit-breaker states?**
**Closed** sends calls through and counts recent failures; crossing a threshold in a time window opens the circuit. **Open** fails calls immediately for a timeout period so the dependency can recover. **Half-open** lets a few trial calls through; success closes the circuit, and a failure opens it again.

```mermaid
stateDiagram-v2
  [*] --> Closed
  Closed --> Open: failure threshold reached
  Open --> HalfOpen: timeout expires
  HalfOpen --> Closed: trial calls succeed
  HalfOpen --> Open: a trial call fails
```

**Question: How do timeouts, retries, and circuit breakers work together?**
Set connection and request timeouts on every remote call. Retry only transient failures, with exponential backoff, jitter, and a retry cap. Run those retries through a circuit breaker, and stop retrying when the breaker is open.

**Question: What should a caller do when the circuit is open?**
Handle the fast failure with a cached or default response, a degraded feature, a fallback, or a clear try-later error. Log state changes so operators can see when a dependency tripped.

---

## Part 2 — API design

### What an API is

**Question: What is an API?**
An **API** is the contract for allowed requests, endpoints, methods, and responses. It hides implementation behind a service boundary.

### API styles

**Question: What are REST, GraphQL, and gRPC?**
**REST** models resources with HTTP methods, is **stateless**, uses many URLs, and returns a fixed response shape. **GraphQL** uses one endpoint and a client-chosen shape, which cuts extra round trips on complex screens; a **query** reads, a **mutation** writes, and a **subscription** streams updates. **gRPC** sends Protocol Buffers over HTTP/2 for internal service traffic.

**Question: How do REST and GraphQL differ on versioning and caching?**
REST versions the URL, such as `/v1` and `/v2`, and caches with HTTP headers. GraphQL keeps one schema, adds fields, and marks old fields `@deprecated`; typical `POST /graphql` uses an application cache, while `GET` with a **persisted query** can use HTTP or CDN caching.

### Design principles and process

**Question: What four properties should an API have?**
Keep naming consistent, cover core use cases, require authentication, authorization, validation, and rate limits, and design for performance with caching, pagination, small payloads, and fewer round trips. A `GET` only reads.

**Question: How does protocol choice shape the API, and what is the design process?**
HTTP fits REST and GraphQL, WebSockets fit realtime push, and gRPC fits server-to-server calls. Identify use cases and constraints, write the contract top-down, bottom-up, or contract-first, then build, deploy, monitor, and retire old versions.

---

## Part 3 — Protocols

### Application layer

**Question: Where do API protocols sit, and what does HTTP carry?**
Application protocols define messages and run on TCP or UDP. HTTP requests name a method, URL, `Host`, and often `Authorization`; responses return a status, `Content-Type`, `Cache-Control`, and a body. `2xx` succeeds, `3xx` redirects, `4xx` is a client error, and `5xx` is a server error.

**Question: Why use HTTPS?**
**HTTPS** is HTTP over **TLS**, which encrypts traffic, detects tampering, and authenticates the server. Use TLS 1.3, keep TLS 1.2 only for compatibility, and disable SSL and TLS 1.0/1.1.

**Question: When do you use WebSockets, AMQP, or gRPC?**
Default to HTTP for request/response, or a **WebSocket** after an HTTP handshake when the server must push; **polling** repeats HTTP requests that often return no new data. Use **AMQP** when a producer publishes to a queue and a consumer pulls when free, and **gRPC** between HTTP/2 services, with **gRPC-Web** for browsers. Also weigh client support, payload size, encryption, and tooling.

### Transport layer

**Question: How do TCP and UDP differ, and how do you choose?**
**TCP** uses a three-way handshake, reorders bytes, and retransmits loss, so payments, login, and HTTP APIs use it. **UDP** skips handshake, ordering, and delivery guarantees, so calls, live streams, and games use it when the next packet matters more than a late one.

```mermaid
flowchart TB
  App[Application: HTTP HTTPS WebSocket AMQP gRPC]
  App --> TCP[TCP: reliable ordered]
  App --> UDP[UDP: fast unordered]
```

---

## Part 4 — RESTful APIs

### Resources and URLs

**Question: How do you model REST resources?**
Use plural noun paths: `/products` for a collection, `/products/{id}` for one item, and `/products/{id}/reviews` for a nested collection. The HTTP method carries the verb.

**Question: How do filtering, sorting, and pagination work?**
Put filters, sort fields, and `page`/`limit` or `offset`/`limit` in query parameters. **Cursor pagination** passes an opaque pointer to the next slice. Always cap `limit`.

### Methods and status codes

**Question: Which HTTP methods implement CRUD, and which are safe or idempotent?**
`GET` reads and is **safe** and **idempotent**. `POST` creates. `PUT` replaces the whole resource and is idempotent, `PATCH` updates selected fields, and `DELETE` removes the resource and is idempotent.

**Question: Which status codes should a REST API return?**
Use `200` for a successful read or update, `201` for create, and `204` for no body. Use `400` for a bad request, `401` for missing or invalid credentials, `403` for valid credentials without permission, `404` for a missing resource, and `500` for a server failure.

**Question: What REST practices keep an API predictable?**
Use plural nouns, the matching method, filtering, sorting, pagination, and a version prefix such as `/api/v1`. Keep `/v1` alive while `/v2` ships.

---

## Part 5 — GraphQL

### Schema and operations

**Question: Why does GraphQL exist, and what belongs in the schema?**
GraphQL lets the client request the exact field tree in one operation. The **schema** declares object types, a root `Query`, a root `Mutation`, and **input types** for mutation arguments.

```graphql
type User { id: ID! name: String! posts: [Post!]! }
type Query { user(id: ID!): User }
type Mutation { createUser(input: CreateUserInput!): User! }
```

**Question: How does a client query or mutate?**
`POST` to `/graphql` with JSON containing `query`, optional `variables`, and optional `operationName`. The selection set names the fields to return.

### Errors and design limits

**Question: How does GraphQL report errors?**
Errors go in an `errors` array and can sit beside partial `data`; non-null `data` uses HTTP `2xx`, and failures with no `data` use `4xx`. Older servers often returned `200` for every body, so always read `errors`. Authenticate before execution and authorize inside resolvers.

**Question: What GraphQL design limits prevent expensive queries?**
Keep the schema modular, cap query depth, name types after the domain, and use input types for mutations.

---

## Part 6 — Authentication

### Identity first

**Question: What is authentication, and which names are easy to mix up?**
**Authentication** answers who the caller is; **authorization** answers what that caller may do. Failed identity returns `401`; valid identity without permission returns `403`. A **JWT** is a token format, **Bearer** means the holder can use it, **OAuth 2.0** authorizes access, **OpenID Connect** authenticates, and **SSO** is login reuse on SAML or OpenID Connect.

```mermaid
flowchart TB
  Caller[Caller] --> Authn[Authentication: who]
  Authn -->|401 if unknown| Reject[Reject]
  Authn --> Authz[Authorization: what]
  Authz -->|403 if denied| Deny[Deny]
  Authz --> Allow[Allow action]
```

### Credential and key methods

**Question: How do Basic, Digest, and API key authentication work?**
**Basic** sends Base64 `username:password` after a `401` challenge and belongs on HTTPS, mostly for internal tools. **Digest** hashes credentials; MD5 Digest is obsolete. An **API key** goes in `Authorization` or `X-API-Key`; store only a hash plus scopes, return `401` if missing or invalid, and revoke leaked keys.

**Question: How does session authentication work?**
After login the server stores a session and the browser keeps the id in a `Secure`, `HttpOnly`, `SameSite` cookie. Later requests send the cookie, and the server looks the session up in Redis or another shared store with TTL.

### Tokens, OAuth, and SSO

**Question: What is a bearer token, and what is a JWT?**
Send `Authorization: Bearer <token>`. A **JWT** is a signed JSON object with claims such as subject, expiry, roles, and scopes. Verify signature, expiry, issuer, and audience, and put no secrets in the encoded payload.

**Question: Why issue both an access token and a refresh token?**
The short-lived **access token** is sent on API calls. The **refresh token** mints a new access token after `401`. Store it in an `HttpOnly; Secure; SameSite` cookie and rotate it on use.

**Question: What do OAuth 2.0 and OpenID Connect do?**
OAuth grants an app limited resource access without the user's password: consent, code, then access token. Use authorization code with **PKCE** (`S256`). **OpenID Connect** adds an **ID token** that identifies the user.

**Question: What is SSO, and which protocols carry it?**
**Single sign-on** reuses one identity-provider login across several apps. **SAML** is XML-based and common in enterprise apps. **OpenID Connect** is the JSON/JWT protocol for modern login.

---

## Part 7 — Authorization

### Models

**Question: What is authorization?**
**Authorization** decides which resources and actions an identified caller may use. Models describe the rules; tokens and OAuth carry the claims those rules check.

**Question: What are RBAC, ABAC, and ACL?**
**RBAC** grants permissions through roles such as admin, editor, and viewer. **ABAC** decides from subject, resource, and environment attributes such as time or location, and is more flexible but harder to manage. An **ACL** lists who may do what on one resource; it is precise and harder to administer at scale, and real systems often combine models.

**Question: How do OAuth and JWTs enforce authorization?**
OAuth access-token scopes limit a third-party app. A JWT can carry `sub`, roles, scopes, `exp`, and `iss`. The API verifies the token, then applies RBAC, ABAC, or ACL rules.

---

## Part 8 — API security

### Controls

**Question: How does rate limiting protect an API?**
Cap requests per window by endpoint, user, or IP, and add a global cap against botnets. Over the cap, return `429 Too Many Requests` and optionally `Retry-After`.

**Question: What does CORS control?**
**CORS** tells a browser which origins may read a response. Allow only trusted front-end origins. It never replaces authentication.

**Question: How do you stop injection, and what do a WAF and a VPN add?**
Bind user input with parameterized queries or an ORM. A **web application firewall** blocks known attack patterns. A **VPN** keeps internal admin APIs off the public internet.

**Question: How do CSRF and XSS differ, and how do you stop them?**
**CSRF** forges a cookie-authenticated write; use CSRF tokens, `SameSite` cookies, and no writes on `GET`. **XSS** injects script into another user's page; encode output, prefer `textContent`, sanitize allowed HTML, and set a Content Security Policy.

---

## Part 9 — Interview building blocks

### Interview method

**Question: How should you run a system design interview?**
Clarify functional and non-functional requirements, estimate QPS, storage, and the read/write ratio, then define the API and data model. Draw the high-level design, then go deep on one or two bottlenecks, failures, and tradeoffs.

```mermaid
flowchart LR
  Req[Requirements] --> Est[Estimates]
  Est --> API[API and data model]
  API --> Design[High-level design]
  Design --> Deep[Deep dive and failures]
```

**Question: How do you estimate capacity?**
Average QPS is daily requests divided by 86,400. Peak QPS is higher than the average, so state the peak factor you assume. Storage is writes per day times bytes per write times retention times replica count.

### Caching and CDN

**Question: What is a cache, and when should you use one?**
A **cache** stores copies of frequently read data in memory so later requests skip a slower store. Use it for read-heavy data that can tolerate some staleness, and keep the source of truth in the database.

**Question: How does cache-aside work?**
On a read, check the cache first. On a miss, load from the database, store the value in the cache, and return it. On a write, update the database, then delete the cached key so the next read reloads it.

```mermaid
flowchart LR
  App[App] --> Cache[(Cache)]
  Cache -->|hit| App
  Cache -->|miss| DB[(Database)]
  DB --> Cache
```

**Question: How do TTL, eviction, and stampedes affect a cache?**
A **TTL** expires a key so stale data cannot live forever. When memory is full, **LRU** evicts least recently used keys and **LFU** evicts least frequently used keys. A **cache stampede** happens when many requests miss the same expired key; add jitter to TTLs, prewarm hot keys, or let one request rebuild the value.

**Question: What does a CDN do?**
A **CDN** caches static and media files at edge locations close to users. On a miss, the edge fetches from the origin. Control freshness with `Cache-Control` TTLs, and refresh files with versioned names or invalidation.

```mermaid
flowchart LR
  User[User] --> Edge[CDN edge]
  Edge -->|hit| User
  Edge -->|miss| Origin[Origin]
  Origin --> Edge
```

### Data at scale

**Question: How do database replicas help reads and failover?**
A **primary** accepts writes and streams changes to **replicas**. Replicas serve reads and can be promoted if the primary fails. Asynchronous replication can lag, so a read right after a write may still see old data.

**Question: What is sharding, and how do you choose a shard key?**
**Sharding** splits data across machines by a **shard key**. A hashed key spreads writes evenly; a range key keeps nearby values together for range queries. Avoid a key that sends most traffic to one hot shard.

```mermaid
flowchart TB
  subgraph Replication
    AppR[App] --> Primary[(Primary writes)]
    Primary --> Replica[(Replica reads)]
  end
  subgraph Sharding
    AppS[App] --> Router[Shard router]
    Router --> SA[(Shard A)]
    Router --> SB[(Shard B)]
  end
```

**Question: What is the CAP tradeoff?**
During a network **partition**, a distributed system can keep **consistency** or **availability**, not both. Payments and bookings usually prefer consistency. Feeds and likes often prefer availability and **eventual consistency**.

### Async work and correctness

**Question: Why put a queue between services?**
A **queue** lets a producer hand off work and return quickly while consumers process at their own pace. Use it for email, transcoding, and other work that should not block the user request.

**Question: What do at-least-once delivery and a dead-letter queue mean?**
**At-least-once** delivery can redeliver a message after a crash, so consumers must be idempotent. After repeated failures, move the message to a **dead-letter queue** for inspection instead of retrying forever.

```mermaid
flowchart LR
  Producer[Producer] --> Queue[Queue]
  Queue --> Consumer[Consumer]
  Consumer -->|success| Done[Done]
  Consumer -->|retries exhausted| DLQ[Dead-letter queue]
```

**Question: What is an idempotency key?**
An **idempotency key** is a client-generated unique value sent with a write, often in `Idempotency-Key`. A retry with the same key returns the original result instead of creating a second charge or order.

**Question: How do you generate unique IDs at scale?**
A **UUID** is a 128-bit identifier that any machine can mint with no coordinator. A time-ordered ID such as **UUIDv7** or a Snowflake-style 64-bit ID combines timestamp, machine id, and sequence so IDs stay unique and roughly sortable.

### Rate limiters and observability

**Question: Which rate-limiter algorithms should you know?**
A **token bucket** refills tokens at a steady rate and allows a configured burst. A **sliding window** counts requests over the last N seconds and avoids the spike at a fixed-window boundary. Return `429` when the limit is exceeded.

**Question: Should a rate limiter fail open or fail closed?**
Fail open when the limiter itself is down and the API should keep serving. Fail closed when the limit is a security boundary, such as login attempts.

**Question: What should you monitor in a designed system?**
Emit **logs** for events, **metrics** for rates and latency, and **traces** for one request across services. Alert on error rate, p99 latency, queue lag, and cache hit rate.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| DNS | Maps a domain name to an IP address |
| SQL / RDBMS | Table-and-join database queried with SQL |
| ACID | Atomicity, consistency, isolation, durability |
| NoSQL | Document, wide-column, key-value, or graph store |
| Vertical scaling | Add resources to one machine |
| Horizontal scaling | Add machines behind a load balancer |
| Load balancer | Spreads traffic across healthy servers |
| Health check | Probe that removes a failed server from rotation |
| SPOF | Component whose failure takes the system down |
| Circuit breaker | Proxy that stops calls to a failing dependency after a failure threshold |
| Half-open | Trial state that tests whether a tripped dependency has recovered |
| API | Contract for requests, endpoints, and responses |
| REST | Resource-oriented, stateless HTTP API |
| GraphQL | Single-endpoint query language with client-selected fields |
| Persisted query | Stored GraphQL document sent by identifier so `GET` can be cached |
| gRPC | HTTP/2 RPC with Protocol Buffers |
| HTTPS / TLS | HTTP encrypted and authenticated with TLS |
| WebSocket | Full-duplex connection after an HTTP handshake |
| Polling | Repeated HTTP requests that check for new data |
| AMQP | Broker protocol for asynchronous queues |
| TCP | Reliable, ordered, connection-oriented transport |
| UDP | Fast transport with no delivery guarantee |
| Idempotent | Repeating the request leaves the same server state |
| Authentication | Proves who the caller is |
| Authorization | Decides what the caller may do |
| Session | Server-side login record keyed by a cookie |
| JWT | Signed token format carrying claims |
| OAuth 2.0 | Delegated authorization with access tokens |
| PKCE | Proof that the client exchanging the code started the login |
| OpenID Connect | Authentication layer on OAuth that returns an ID token |
| SSO | One login reused across several apps |
| RBAC | Permissions granted through roles |
| ABAC | Permissions from subject, object, and environment attributes |
| ACL | Per-resource list of who may do what; harder to manage at scale |
| Rate limit | Cap on requests per window; excess returns 429 |
| CORS | Browser rule for which origins may read a response |
| CSRF | Forged cookie-authenticated request from another site |
| XSS | Injected script that runs in another user's browser |
| Cache-aside | App loads the cache on a miss and deletes the key after a write |
| TTL | Time after which a cached value expires |
| LRU | Evicts the least recently used cache entries |
| CDN | Edge network that caches content close to users |
| Replica | Copy of a primary database used for reads or failover |
| Shard key | Field that decides which machine stores a record |
| CAP | During a partition, choose consistency or availability |
| Eventual consistency | Replicas converge after a delay |
| Dead-letter queue | Holds messages that failed processing after retries |
| Idempotency key | Client key that makes a retried write safe |
| UUID | 128-bit identifier generated without a central coordinator |
| Token bucket | Rate limiter that refills tokens and allows bursts |
| Trace | Path of one request across services |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
