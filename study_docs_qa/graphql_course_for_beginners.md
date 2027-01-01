# GraphQL Course for Beginners — Q&A

Fast-reference notes for Net Ninja's *GraphQL Course for Beginners* (freeCodeCamp.org), extended with current GraphQL practice for intermediate use.
**GraphQL vs REST → queries → Apollo Server → schema → resolvers → variables → related data → mutations → fragments → pagination → errors → auth → security → subscriptions.**

---

## Part 1 — What is GraphQL

### Query language and transport

**Question: What is GraphQL?**
**GraphQL** is a query language for an API and a runtime that executes those queries against a **schema** you define. The client names the fields it wants, and the server returns JSON in that same shape, usually over HTTP to one endpoint such as `/graphql`.

**Question: How does GraphQL differ from a REST API?**
A REST API exposes many URLs, each with a fixed resource shape. A GraphQL API exposes one endpoint, and the client chooses fields and nested related data in the operation. Both still travel over HTTP; GraphQL adds a typed query language on top.

**Question: What are over-fetching and under-fetching?**
**Over-fetching** is receiving more fields than the screen needs. **Under-fetching** is receiving too little data in one response, so the client must call more endpoints. GraphQL stops both: the client lists only the fields it needs, and nested selection sets pull related objects in the same operation.

```mermaid
flowchart LR
  Client["Client"] -->|"POST /graphql"| Server["GraphQL server"]
  Server --> Parse["Parse"]
  Parse --> Validate["Validate against schema"]
  Validate --> Execute["Run resolvers"]
  Execute --> Store["Data source"]
  Execute -->|"JSON data and errors"| Client
```

**Question: What is a mutation?**
A **mutation** is a GraphQL operation that creates, updates, or deletes data. Allowed writes live on the `Mutation` type; allowed reads live on `Query`.

**Question: What do a GraphQL HTTP request and response contain?**
Send `POST` with `Content-Type: application/json` and a body whose `query` field holds the operation text, plus optional `variables` and `operationName`. Queries may also use `GET`; mutations use `POST`. A successful result sits under `data` and mirrors the query; failures sit under `errors`, and a field error during execution can return both.

**Question: What happens to an operation before resolvers run?**
The server **parses** the document, then **validates** it against the schema. Unknown fields, missing selection sets on objects, and illegal fragments fail validation and return `errors` with no `data`. Execution starts only after validation succeeds.

---

## Part 2 — Query basics

### Fields and selection sets

**Question: How do you write a GraphQL query?**
Start with `query`, an optional operation name, then a selection set in curly braces. Each requested field must exist on the type at that point in the schema. Keep the `query` keyword when you declare variables or an operation name. Named operations show up in logs and traces, and the name is required when one document contains several operations.

```graphql
query ReviewsQuery {
  reviews { id rating content }
}
```

**Question: What is a selection set?**
A **selection set** is the list of fields inside `{ }` for an object. Scalar and enum fields are leaves. Object fields need their own nested selection set. The JSON result uses the same names and nesting.

**Question: What is the graph in a GraphQL API?**
The **graph** is the connected set of types and relationships in the schema. A query **enters** at a field on `Query`, then walks related fields the schema exposes.

```mermaid
flowchart TD
  Query["Query"] --> Reviews["reviews"]
  Query --> Games["games"]
  Query --> Authors["authors"]
  Reviews --> Review["Review"]
  Review --> Author["author"]
  Review --> Game["game"]
  Author --> AR["reviews"]
  Game --> GR["reviews"]
```

**Question: How do you fetch nested related data in one query?**
After you select an object field, open another selection set and name the related field, then the fields you want on that type. One request can return a review, its author, and that author's other reviews.

```graphql
query ReviewWithAuthor {
  review(id: "1") {
    rating
    author { name reviews { id rating } }
  }
}
```

---

## Part 3 — Making a GraphQL server

### Apollo Server setup

**Question: What do you install to run Apollo Server?**
Create a Node project, set `"type": "module"` for `import` and top-level `await`, then install `@apollo/server` and `graphql`. Use a current Node.js release that meets Apollo Server's getting started requirement (currently Node.js v22.18.0 or later).

```bash
npm init --yes && npm pkg set type="module"
npm install @apollo/server graphql
```

**Question: What two pieces does `ApolloServer` need?**
Pass `typeDefs` (the schema as a GraphQL SDL string) and `resolvers` (functions that load data for schema fields). Prefix the SDL template with `#graphql` so editors highlight it.

**Question: How do you start a standalone Apollo Server?**
Construct `ApolloServer`, then call `startStandaloneServer` from `@apollo/server/standalone`. The default port is `4000`. Standalone mode is for prototyping; production apps usually mount Apollo Server on Express, Fastify, or another framework.

```javascript
import { ApolloServer } from "@apollo/server";
import { startStandaloneServer } from "@apollo/server/standalone";

const server = new ApolloServer({ typeDefs, resolvers });
const { url } = await startStandaloneServer(server, { listen: { port: 4000 } });
console.log(`Server ready at ${url}`);
```

**Question: How do you test queries against a local Apollo Server?**
Open the printed URL. Apollo Server serves **Apollo Sandbox** there (older lessons called this Explorer). Sandbox needs **introspection**, which Apollo Server enables in development. Turn introspection off in production.

**Question: How do you pass per-request data into resolvers?**
Give `startStandaloneServer` a `context` function. It runs once per operation and returns the object every resolver receives as `contextValue`. Put the current user, database handles, and DataLoaders there.

```javascript
const { url } = await startStandaloneServer(server, {
  context: async ({ req }) => ({
    user: await loadUser(req.headers.authorization),
  }),
  listen: { port: 4000 },
});
```

---

## Part 4 — Schema and types

### SDL and the type system

**Question: What is a GraphQL schema?**
The **schema** is the contract for the API: object types, fields, arguments, relationships, and allowed operations. Incoming operations are validated against it before resolvers run. **typeDefs** are that schema written in GraphQL's schema definition language (SDL), using `type`, `name: Type`, and `#` comments. The schema can match the database closely, or hide and reshape stored fields.

**Question: What scalar types does GraphQL include?**
Five built-in **scalars** cover most fields: `Int`, `Float`, `String`, `Boolean`, and `ID`. `ID` serializes like a string and marks a unique key. You can add custom scalars such as `Date` when you also define how they serialize.

**Question: How do you define an object type?**
Use `type Name { field: Type }` with no commas between fields. A field type is another object, a scalar, an enum, or a list of those.

```graphql
type Game {
  id: ID!
  title: String!
  platform: [String!]!
}
```

**Question: What do `!` and `[]` mean on a type?**
`!` means **non-null**. `[]` means a **list**. `[String!]!` is a required list of required strings. `[String!]` may be `null` as a whole and cannot contain `null` items. `[String]!` is a required list that may contain `null` items. An empty list `[]` is valid for a non-null list.

**Question: When should a field be non-null?**
GraphQL fields are nullable by default, so one failed field can return `null` without failing the whole request. Mark a field non-null only when clients can rely on a value always being present. If a non-null field fails, GraphQL nulls the parent until it reaches a nullable field.

**Question: What is the `Query` type?**
Every schema needs a `Query` type. Its fields are the **entry points** a client may start from, and each field declares a return type. Clients can request only the root fields listed there.

**Question: How do you require an argument on a field?**
Declare the argument in parentheses and add `!` when the client must send it: `review(id: ID!): Review`. Arguments are always named in the operation: `review(id: "1")`.

**Question: What is an enum?**
An **enum** is a scalar limited to a fixed set of values, such as `SWITCH` or `PS5`. The schema rejects any other value. Use an enum when a field or argument has a closed list of options.

```graphql
enum Platform { SWITCH PS5 XBOX }
```

---

## Part 5 — Resolver functions

### Loading data for fields

**Question: What is a resolver?**
A **resolver** returns the value for one schema field. Query and mutation fields need resolvers that fetch or change data. Apollo Server supplies a **default resolver** for ordinary object fields: it reads the same-named property from the parent object.

**Question: How do you write resolvers for root query fields?**
Put them under `Query` in the resolver map, using the same field names as the schema. Return the list or object the field promises. The data source can be memory, a database, or another API. Resolvers may return a Promise; GraphQL waits for it.

```javascript
const resolvers = {
  Query: {
    games() { return db.games; },
    reviews() { return db.reviews; },
    authors() { return db.authors; },
  },
};
```

**Question: Why can a resolver return a full object when the client asked for fewer fields?**
The root resolver returns the object or list. Apollo Server then resolves only the fields in the selection set. You return the record; GraphQL trims the response to the requested fields.

**Question: What arguments does a resolver receive?**
In order: `parent` (the previous resolver's value), `args` (this field's arguments), `contextValue` (per-operation shared data such as the current user), and `info` (execution details). Root `Query` fields usually ignore `parent`. Read a query argument with `args.id`.

**Question: What happens when a resolver returns `null` for a non-null field?**
If the field is nullable, the response stores `null` there. If the field is non-null, GraphQL nulls the parent until it reaches a nullable field, and it adds an error to `errors`.

---

## Part 6 — Query variables

### Single-record entry points

**Question: How do you let clients fetch one record by id?**
Add a `Query` field that takes a required `ID` and returns one object, then write a matching resolver. `Array.find` is enough for in-memory data; a real app queries the store.

```graphql
type Query {
  review(id: ID!): Review
  game(id: ID!): Game
  author(id: ID!): Author
}
```

```javascript
review(_, args) {
  return db.reviews.find((review) => review.id === args.id);
}
```

**Question: How do you pass variables from the client?**
(1) Declare `$id: ID!` on the operation. (2) Pass `$id` into the field argument. (3) Send JSON variables such as `{ "id": "1" }`. Variable types must be scalars, enums, or input objects. If the field argument is non-null, the variable must be non-null too. Variables keep the operation text stable and typed, so client code only swaps the variables object.

```graphql
query ReviewQuery($id: ID!) {
  review(id: $id) {
    rating
    content
  }
}
```

---

## Part 7 — Related data

### Relationships and nested resolvers

**Question: How do you declare relationships in the schema?**
Add fields whose types are other objects: `Review.game: Game!`, `Review.author: Author!`, `Game.reviews: [Review!]`, `Author.reviews: [Review!]`. A related-review list can be empty when a game or author has none.

**Question: How do you resolve a nested relationship field?**
Stored records often keep foreign keys such as `author_id` and `game_id`, while the schema exposes `author` and `game` as objects. Register a resolver under the parent type name, read the foreign key from `parent`, then find the related row or rows.

```javascript
Review: {
  author: (parent) => db.authors.find((a) => a.id === parent.author_id),
  game: (parent) => db.games.find((g) => g.id === parent.game_id),
},
Game: {
  reviews: (parent) => db.reviews.filter((r) => r.game_id === parent.id),
},
Author: {
  reviews: (parent) => db.reviews.filter((r) => r.author_id === parent.id),
},
```

**Question: What is a resolver chain?**
A **resolver chain** is the sequence GraphQL runs as a query walks the graph. `Query.review` returns a review; `Review.game` receives that review as `parent`; `Game.reviews` receives that game as `parent`. Sibling fields at the same level can run in parallel.

```mermaid
flowchart LR
  Q["Query.review"] --> R["Review"]
  R --> G["Review.game"]
  G --> Game["Game"]
  Game --> GR["Game.reviews"]
```

**Question: What is the N+1 problem in nested resolvers?**
Loading a list, then running one extra lookup per item, produces **N+1** data-source calls. Ten reviews that each resolve `author` can become one list query plus ten author queries. Field resolvers run independently, so GraphQL does not batch those lookups for you.

**Question: How does DataLoader fix N+1?**
**DataLoader** collects `.load(id)` calls from one event-loop tick, runs one batch function, and caches repeats for that request only. Create a new loader per request, put it on `contextValue`, and return batch results in the same order as the input keys.

```javascript
import DataLoader from "dataloader";

function createAuthorLoader() {
  return new DataLoader(async (ids) => {
    const authors = await getAuthorsByIds(ids);
    return ids.map((id) => authors.find((author) => author.id === id) ?? null);
  });
}

// in context: { authorLoader: createAuthorLoader() }
Review: {
  author: (parent, _, { authorLoader }) => authorLoader.load(parent.author_id),
}
```

---

## Part 8 — Mutations

### Adding and deleting data

**Question: How do you declare mutations in the schema?**
Add a `Mutation` type and list each write as a field with arguments and a return type. Clients start a write with the `mutation` keyword. Top-level mutation fields in one operation run **in series**. Serial execution is separate from a database transaction: a later field can fail after an earlier field already wrote.

```graphql
type Mutation {
  deleteGame(id: ID!): [Game]
  addGame(game: AddGameInput!): Game
}
```

**Question: How do you send a mutation from the client?**
Use `mutation`, declare variables, call the mutation field, and select fields from the returned object. Pass values in the `variables` JSON.

```graphql
mutation DeleteGame($id: ID!) {
  deleteGame(id: $id) { id title }
}
```

**Question: What is an input type?**
An **input** type groups fields you pass into an argument, which is the usual way to send a new record. Declare it with the `input` keyword. Input fields may be scalars, enums, or other inputs.

```graphql
input AddGameInput {
  title: String!
  platform: [String!]!
}
```

**Question: How do you add a record in a mutation resolver?**
Read the input from `args`, assign a server-generated `id`, persist the record, and return the created object. Use a unique-id library in production. In-memory arrays reset when the process restarts.

```javascript
addGame(_, args) {
  const game = { ...args.game, id: crypto.randomUUID() };
  db.games.push(game);
  return game;
}
```

**Question: How do you delete a record in a mutation resolver?**
Take the `id` from `args`, remove that record from the store, and return the type declared in the schema. Common returns are the remaining list, the deleted object, or the deleted `id`.

**Question: What is a purpose-built mutation?**
Name the write after the client action, such as `updateGameTitle`, and require the arguments that action needs. A generic `updateGame` with many optional fields hides which inputs are required for each change.

---

## Part 9 — Update mutation

### Editing existing data

**Question: How do you update a record?**
Declare a mutation that takes the record `id` plus the fields to change, then return the updated object. Keep `id` as its own argument: it identifies the row.

```graphql
input EditGameInput {
  title: String
  platform: [String!]
}

type Mutation {
  updateGame(id: ID!, edits: EditGameInput!): Game
}
```

**Question: Why use a separate input type for updates?**
Create inputs usually require every field needed to insert a row. Update inputs leave fields optional so the client can send only the properties that change.

**Question: How does an update resolver apply partial edits?**
Find the record by `args.id`. Merge existing properties with `args.edits` so omitted fields stay as they were. Persist the result and return the updated record. A mutation should return data the client needs after the write; the schema must name some return type even for deletes.

```javascript
updateGame(_, args) {
  db.games = db.games.map((g) => (g.id === args.id ? { ...g, ...args.edits } : g));
  return db.games.find((g) => g.id === args.id);
}
```

---

## Part 10 — Aliases, fragments, and directives

### Reusing and shaping queries

**Question: What is an alias?**
An **alias** renames a field in the response. Use one when the same field appears twice with different arguments, because response keys otherwise collide.

```graphql
query TwoGames {
  first: game(id: "1") { title }
  second: game(id: "2") { title }
}
```

**Question: What is a fragment?**
A **fragment** is a named selection set on one type. Spread it with `...FragmentName` wherever that type appears, so repeated field lists stay in one place.

```graphql
fragment GameCard on Game {
  id
  title
  platform
}

query Games {
  games { ...GameCard }
}
```

**Question: What are `@include` and `@skip`?**
These built-in **directives** change which fields run. `@include(if: $flag)` keeps the field when `$flag` is true. `@skip(if: $flag)` drops it when `$flag` is true. Use them for optional UI sections without building query strings by hand.

**Question: What is `__typename`?**
`__typename` is a meta field that returns the object type name, such as `"Game"`. Clients use it to tell union or interface results apart and to build cache keys with a type-local id.

---

## Part 11 — Interfaces and unions

### Abstract types

**Question: What is an interface?**
An **interface** lists fields that every implementing object type must include. Query the shared fields directly. To read a field that exists only on one implementing type, use an inline fragment: `... on Droid { primaryFunction }`.

```graphql
interface Node { id: ID! }
type Game implements Node {
  id: ID!
  title: String!
}
```

**Question: What is a union?**
A **union** is a field that can return one of several object types and shares no fields of its own. Every selection on a union needs fragments, plus `__typename` when the client must branch on the concrete type.

```graphql
union SearchResult = Game | Author
```

**Question: How do you resolve an interface or union?**
Apollo Server needs `__resolveType` on the abstract type. It inspects the returned object and returns the concrete type name, such as `"Game"`. Without it, the server cannot choose which object resolvers to run.

---

## Part 12 — Pagination

### Lists that can grow

**Question: Why paginate list fields?**
An unbounded list can return more rows than the client or the database should handle in one request. Any list that can grow should take a page size and a way to ask for the next page.

**Question: Why prefer cursor pagination over offset pagination?**
**Offset** pagination (`limit` / `offset`) gets slower on large tables and can skip or repeat rows when items are inserted between requests. **Cursor** pagination asks for `first` items `after` an opaque cursor from the previous page, so the server can change the underlying strategy later.

**Question: What is a connection?**
A **connection** is the Relay-style page object: `edges` with `cursor` and `node`, plus `pageInfo` with `endCursor` and `hasNextPage`. Clients page with `first` and `after`. Encode cursors, often as base64, and treat them as opaque.

```graphql
type GameConnection {
  edges: [GameEdge!]!
  pageInfo: PageInfo!
}
type GameEdge {
  cursor: String!
  node: Game!
}
type PageInfo {
  endCursor: String
  hasNextPage: Boolean!
}
type Query {
  games(first: Int!, after: String): GameConnection!
}
```

```mermaid
flowchart LR
  Client["Client"] -->|"games first after"| Conn["GameConnection"]
  Conn --> Edges["edges"]
  Edges --> Node["node Game"]
  Edges --> Cursor["cursor"]
  Conn --> Page["pageInfo hasNextPage endCursor"]
  Page -->|"next after = endCursor"| Client
```

---

## Part 13 — Errors

### Top-level errors and errors as data

**Question: When do you use the top-level `errors` array?**
Use `errors` for exceptional failures: syntax, validation, missing authentication, or a database outage. Mask internal messages in production so responses do not leak schema or server details.

**Question: What are errors as data?**
Expected domain failures, such as a taken username or a missing required field, belong in the schema as typed payload fields. Clients can select `userErrors` and branch on a stable `code`. Introspection then documents those failures.

```graphql
type AddGamePayload {
  game: Game
  userErrors: [UserError!]!
}
type UserError {
  message: String!
  field: [String!]
  code: UserErrorCode!
}
enum UserErrorCode { TITLE_TAKEN INVALID_PLATFORM }
```

**Question: How do you choose between the two error styles?**
Infrastructure and invalid GraphQL go in top-level `errors`. Business-rule and input-validation failures go in the mutation payload. A payload can still return `userErrors` with HTTP success, because GraphQL reports operation results in the JSON body.

---

## Part 14 — Authentication and authorization

### Identity and permission

**Question: Where does authentication happen?**
Authenticate in HTTP middleware **before** GraphQL execution. Put the hydrated user on `contextValue`. Resolvers then read `contextValue.user` instead of parsing tokens themselves.

**Question: Where does authorization happen?**
**Authorization** decides whether that user may see or change a field or record. Put the rule in the business-logic layer and call it from the resolver, so REST handlers and GraphQL share one check. Returning `null` for a hidden field is a common pattern when the field is nullable.

**Question: Can the schema declare auth rules?**
A type-system directive such as `@auth` can mark protected fields. The directive still has to call the same business-logic check. Schema markers document the rule; they do not replace the check.

---

## Part 15 — Security and demand control

### Protecting a GraphQL API

**Question: Why can a GraphQL query overload a server?**
Clients choose depth, breadth, and aliases. Nested lists such as `author { reviews { author { reviews } } }` can grow exponentially. Alias batches can repeat an expensive field many times in one operation.

**Question: Which demand controls should a GraphQL API use?**
Paginate large lists. Limit query depth, and use a smaller limit for nested lists. Limit aliases, top-level fields, and batched operations. Add rate limits, and use query-cost analysis when some fields are much more expensive than others.

**Question: What are trusted documents?**
**Trusted documents** (also called persisted queries) are an allowlist of operations your own clients may run. At runtime the client sends a document id, usually a hash, and the server executes only known documents. This fits first-party apps. Public APIs cannot know every client operation in advance.

**Question: Should production hide introspection and error details?**
Disable introspection for first-party production APIs, and return generic execution errors. Those steps reduce schema discovery. They are not enough alone: keep authorization, pagination, and demand limits in place. Validate and sanitize argument values in business logic; GraphQL types do not strip unsafe HTML from strings.

---

## Part 16 — Subscriptions

### Real-time updates

**Question: What is a subscription?**
A **subscription** is a long-lived read that pushes a new result when a server event happens, such as `reviewCreated`. Declare fields on the `Subscription` type. Each subscription operation may select only one root field.

```graphql
type Subscription {
  reviewCreated: Review!
}

subscription OnReview {
  reviewCreated { id rating }
}
```

**Question: How do subscriptions usually run?**
The server publishes an event to a pub/sub system when data changes. The subscription resolver returns an async iterator for that event. Transport is usually WebSocket or server-sent events. Use subscriptions for frequent incremental updates; polling is enough when data changes rarely.

**Question: How do you add subscriptions to Apollo Server?**
`startStandaloneServer` does not support subscriptions. Switch to `expressMiddleware`, then attach `graphql-ws` on a WebSocket server. The older `subscriptions-transport-ws` library is no longer maintained. Import `useServer` from `graphql-ws/use/ws`.

```javascript
Subscription: {
  reviewCreated: {
    subscribe: () => pubsub.asyncIterableIterator(["REVIEW_CREATED"]),
  },
}
```

---

## Part 17 — Schema evolution and caching

### Changing and reusing data

**Question: How do you evolve a GraphQL schema?**
Add new types and fields. Clients receive only the fields they request, so additive changes are safe. Avoid breaking changes and versioned URLs. Mark old fields with `@deprecated(reason: "...")` and remove them after clients migrate.

**Question: Why expose a globally unique id?**
HTTP caches key REST resources by URL. GraphQL objects need a stable identity for client caches. Give each object an `id` that is unique across types, or combine `__typename` with a type-local id. The optional `Node` interface plus `node(id:)` lets a client refetch any object by that global id.

**Question: What should a mid-level GraphQL schema aim for?**
Name fields after client use cases. Paginate growing lists. Keep nullability honest. Return mutation payloads the UI can use. Hide storage details such as join-table columns unless the client needs them.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| GraphQL | Query language and runtime for typed API operations |
| Schema | Contract of types, fields, arguments, and operations |
| SDL | Schema definition language used to write `typeDefs` |
| Query | Read operation and the root type of read entry points |
| Mutation | Write operation and the root type of write entry points |
| Subscription | Long-lived read that pushes updates after server events |
| Selection set | Fields requested on an object, down to scalar leaves |
| Scalar | Leaf type: `Int`, `Float`, `String`, `Boolean`, or `ID` |
| Enum | Scalar limited to a fixed set of named values |
| Non-null (`!`) | The value must be present |
| List (`[]`) | The field or argument is an array |
| Resolver | Function that returns the value for one schema field |
| Default resolver | Reads a same-named property from the parent object |
| `parent` | Result of the previous resolver in the chain |
| `args` | Arguments passed to the current field |
| `contextValue` | Per-operation shared data for every resolver |
| Variable | Named dynamic value declared with `$` and sent as JSON |
| Input type | Group of fields passed into an argument |
| Alias | Response name that lets one field run twice with different arguments |
| Fragment | Named selection set reused on one type |
| Interface | Shared fields that implementing object types must include |
| Union | Field that returns one of several object types |
| Over-fetching | Response includes fields the client does not need |
| Under-fetching | One response lacks data, so more requests follow |
| Resolver chain | Nested resolvers that walk related types |
| N+1 problem | One list load plus one extra lookup per item |
| DataLoader | Per-request batching and cache for repeated lookups |
| Connection | Cursor page object with `edges` and `pageInfo` |
| Errors as data | Domain failures returned as typed payload fields |
| Trusted documents | Allowlist of operations a first-party client may run |
| Introspection | Schema query used by tools such as Apollo Sandbox |
| Apollo Server | Node.js GraphQL server that runs a schema and resolvers |
| Apollo Sandbox | Browser IDE served by a local Apollo Server |

---

## Formulas

- **Install:** `npm install @apollo/server graphql`
- **Start:** `new ApolloServer({ typeDefs, resolvers })` then `startStandaloneServer`
- **Query:** `query Name($id: ID!) { field(id: $id) { leaf } }`
- **Mutation:** `mutation Name($input: Input!) { field(input: $input) { leaf } }`
- **Subscription:** `subscription Name { event { leaf } }`
- **HTTP body:** `{ "query": "...", "variables": { }, "operationName": "Name" }`
- **Non-null list of non-null items:** `[Type!]!`
- **Cursor page:** `games(first: 10, after: $cursor) { edges { cursor node { id } } pageInfo { hasNextPage endCursor } }`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
