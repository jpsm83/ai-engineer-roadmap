# MCP Crash Course: Everything You Need to Know — Study Reference

Study notes for Traversy Media's *MCP Crash Course: Everything You Need to Know* (YouTube), plus current Model Context Protocol, host, and SDK facts.
**Problem MCP solves → hosts, clients, and servers → MCP and tool calling → tools, resources, and prompts → transports → install, config, and scope → TypeScript and Python servers → remote servers and multi-server workflows → security → debugging → when to use MCP.**

---

## How to use this file

Learn four facts first: the **host** runs the model, the **MCP client** talks to one server, a **tool** is a named function with a schema, and the model asks the host to run that tool. Then learn resources and prompts, install scope, one local server, one remote server, the trust rules, and how to debug a failed connection. The rest of this file is the map around those facts.

---

## Part 1 — What MCP is

### The problem

An LLM can generate text from its training data. It cannot, by itself, read your order database, a Notion workspace, or a live Google Maps listing. Before a shared protocol, each AI app needed a custom integration for each service, or a one-off CLI.

**Model Context Protocol (MCP)** is an open protocol that lets an AI application discover and use external capabilities through one client-server contract. The host lists what a server offers, the model chooses a capability, and the host runs it.

MCP standardizes the connection. Tool quality and safety still depend on the server you trust and the actions its tools can take.

### Hosts, clients, and servers

| Role | Meaning | Examples |
| --- | --- | --- |
| Host | The AI application that talks to a model and manages connections | Claude Code, Claude Desktop, Codex, Cursor |
| Client | The connector inside the host that keeps one connection to one server | One client per configured server |
| Server | A program that exposes capabilities | A local order-status process, Notion, Apify |

A **local** server usually runs on the same machine as the host and uses **stdio**. A **remote** server runs as a hosted service and uses **Streamable HTTP**. The USB-hub picture still holds: the host is the laptop, each service is a peripheral with its own MCP server, and MCP is the shared plug.

```mermaid
flowchart LR
  User[User] --> Host[MCP host]
  Host --> Model[LLM]
  Host --> C1[MCP client]
  Host --> C2[MCP client]
  C1 --> S1[Local server]
  C2 --> S2[Remote server]
  S1 --> Data1[Orders or files]
  S2 --> Data2[Notion Apify or another API]
```

The model never opens a socket to the server. It can only ask the host to run a named tool. Depending on the host and its settings, the first call may wait for your approval.

### Layers and messages

MCP has two layers. The **data layer** is JSON-RPC 2.0: discovery, tools, resources, prompts, and notifications. The **transport layer** moves those messages and handles connection setup and auth.

Current protocol revision `2026-07-28` is **stateless**. Each request carries the protocol version and client capabilities in `_meta`. A client may send `server/discover` first to learn supported versions, capabilities, and server identity. The same JSON-RPC methods work on every transport.

A server can return `instructions` from discovery. Hosts may put that text in the model context so the model knows the order of tools or a rate limit. Enforce permissions and limits in server code. The model may ignore the instructions.

### MCP and tool calling

**Tool calling**, also called function calling, is the model loop: the app gives the model tool schemas, the model returns a tool name and arguments, the app runs the tool, and a later model call sees the result.

MCP is the shared contract that lets a host discover those tools from an external server and run them through one protocol. The host still does the tool-calling loop. MCP supplies the list, the schema, the transport, and the result format.

| Piece | Tool calling | MCP |
| --- | --- | --- |
| Who defines the tool | Your app, in the model request | An MCP server, via `tools/list` |
| Who runs the tool | Your app, or a platform tool | The MCP server, after the host calls `tools/call` |
| Reuse across hosts | You rewrite the integration per app | The same server can serve Claude Code, Codex, Cursor, and others |

Use ordinary tool calling when your app already owns the function. Use MCP when several hosts need the same discoverable capability.

---

## Part 2 — What a server exposes

### Tools, resources, and prompts

A server can offer three core primitives:

| Primitive | Job | Who usually decides to use it |
| --- | --- | --- |
| Tool | An action the model can invoke: search, query, create, send | The model |
| Resource | Read-only context such as a file, schema, or record | The host application |
| Prompt | A reusable template the user can pick | The user |

Who decides is the split that matters. A tool runs because the model chose it. A resource is attached because the host chose it. A prompt runs because the user picked it. A resource is close to HTTP `GET`: it loads data. A tool is close to HTTP `POST`: it does work and may change state.

This crash course focuses on **tools**. Discovery uses `tools/list`. Execution uses `tools/call`. A tool definition has a **name**, a **description**, and an **input schema**. The description is how the model decides when to call it. The schema is how the model fills the arguments.

### Resources

A **resource** is read-only data with a URI, such as `file:///docs/readme.md` or `orders://1042`. The host lists resources with `resources/list`, lists URI patterns with `resources/templates/list`, and reads one with `resources/read`. A **resource template** is a parameterized URI such as `users://{userId}/profile`. The host fills the parameter and then reads the concrete URI.

Use a resource when the host should load context. Use a tool when the model must decide to fetch or change something. A file-backed resource must resolve the real path and reject anything outside the allowed root. Client-supplied paths can contain `..` or a symlink.

### Prompts

A **prompt** is a reusable message template the user invokes by name, often as a slash command or menu item. The host lists prompts with `prompts/list` and fetches one with `prompts/get`. Prompt arguments are strings. Put the expected format in the argument description. The server returns messages with a `role` and content. The host then sends those messages to the model.

A client may also offer **elicitation**: the server asks the user for more input or confirmation. Roots, sampling, and protocol logging are deprecated as of `2026-07-28`. Pass paths as tool arguments or resource URIs. Call model APIs directly. Log stdio servers to `stderr`.

### Protocol methods

| Primitive | List | Use |
| --- | --- | --- |
| Tools | `tools/list` | `tools/call` |
| Resources | `resources/list`, `resources/templates/list` | `resources/read` |
| Prompts | `prompts/list` | `prompts/get` |

A client only calls methods the server declared in its capabilities.

### The tool-call path

```mermaid
sequenceDiagram
  participant User
  participant Host
  participant Model
  participant Client
  participant Server
  User->>Host: Ask for order ORD-1042
  Host->>Client: tools/list
  Client->>Server: List tools
  Server-->>Client: Names descriptions schemas
  Host->>Model: User text plus tool schemas
  Model-->>Host: Call get-order-status with orderId
  Host->>User: Approve the call if required
  Host->>Client: tools/call
  Client->>Server: Run the tool
  Server-->>Client: content text or structured result
  Client-->>Host: Tool result
  Host->>Model: Result in the conversation
  Model-->>User: Answer from the tool output
```

A tool result is a `content` array. The usual block is `{ "type": "text", "text": "..." }`. A server may also return images, audio, resource links, or `structuredContent` that matches an `outputSchema`. Mark a readable failure with `isError: true` so the model can retry.

### JSON-RPC on the wire

Every MCP call is a JSON-RPC 2.0 message. A request has `jsonrpc`, `id`, `method`, and `params`. A successful result uses the same `id`. Current requests also carry protocol version and capabilities in `_meta`.

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get-order-status",
    "arguments": { "orderId": "ORD-1042" }
  }
}
```

A tool execution error stays inside a normal result with `isError: true`, so the model can read it and retry. A protocol error, such as an unknown method or invalid prompt arguments, is a JSON-RPC error. Hosts should show tool execution errors to the model. Protocol errors are harder for the model to recover from.

If a `tools/call` response is lost, the tool may already have run. Retry only when the tool is safe to repeat.

### Tool annotations

Optional **annotations** describe tool behavior to the host:

| Hint | Meaning when true |
| --- | --- |
| `readOnlyHint` | The tool does not change its environment |
| `destructiveHint` | The tool may delete or overwrite. Meaningful when the tool is not read-only |
| `idempotentHint` | Repeating the same call has no extra effect |
| `openWorldHint` | The tool talks to outside systems, such as the web |

Annotations are hints. A host must treat them as untrusted unless the server is trusted. Defaults are cautious: a tool with no annotations is treated as able to write, possibly destructive, not idempotent, and open-world. Set `readOnlyHint: true` on lookup tools you own.

---

## Part 3 — Transports

### Stdio and Streamable HTTP

**Stdio** uses the process stdin and stdout. The host starts the server as a local child process. This is the usual choice for a server that needs local files, a local database socket, or a custom script.

**Streamable HTTP** sends each client-to-server message as HTTP POST to one MCP URL. The server may answer with JSON or with Server-Sent Events for that request. This is the recommended transport for hosted services. Auth uses normal HTTP methods: OAuth, a bearer token, an API key, or custom headers. MCP recommends OAuth for user sign-in.

The older HTTP+SSE transport is deprecated. Prefer Streamable HTTP. Claude Code still accepts `--transport sse` for a service that has only an SSE URL.

On a stdio server, **stdout is the protocol channel**. Log with `console.error` or another stderr path. One `console.log` can corrupt the JSON-RPC stream. If the start command prints npm banners, run it with `--silent`.

---

## Part 4 — Installing a server

### Connectors, plugins, and commands

Desktop apps often offer a **connector**: a hosted MCP server linked to your account with OAuth. A **plugin** is a package that can bundle MCP servers with skills, agents, and hooks. Both still speak MCP.

Use a command or a config file when you need the CLI, a local server, or a server that has no connector. After you add a server, restart or reload the host, then inspect the connection.

| Host | Add a remote server | Add a local server | Inspect |
| --- | --- | --- | --- |
| Claude Code | `claude mcp add --transport http <name> <url>` | `claude mcp add --transport stdio <name> -- <command> [args...]` | `/mcp`, `claude mcp list` |
| Codex | `codex mcp add <name> --url <url>` | `codex mcp add <name> -- <command> [args...]` | `codex mcp list`, `/mcp` |
| Cursor | `url` in `mcp.json` | `command` and `args` in `mcp.json` | Customize → MCPs |

Claude Code puts host flags before `--`. Everything after `--` is the server command. Codex uses the same `--` split for stdio servers. Cursor stores project servers in `.cursor/mcp.json` and personal servers in `~/.cursor/mcp.json`. Project config wins when the same name appears in both.

Official remote URLs used in this course:

- Notion: `https://mcp.notion.com/mcp`
- Apify: `https://mcp.apify.com`

Notion's legacy SSE URL `https://mcp.notion.com/sse` is scheduled to retire on 23 February 2027. Use `/mcp`.

### Claude Code scopes

Scope decides where a server loads and whether teammates get it.

| Scope | Who gets it | Where it is stored |
| --- | --- | --- |
| `local` (default) | You, in the project where you added it | `~/.claude.json` under that project path |
| `user` | You, in every project on this machine | `~/.claude.json` top-level `mcpServers` |
| `project` | Everyone who clones the repo, after they approve it | `.mcp.json` in the project root |

Use `local` for an experimental server or a server that holds a private credential. Use `user` for a service you want in every project, such as Notion. Use `project` when the whole team needs the same server, then commit `.mcp.json`. Keep secrets out of that committed file. If the same name exists in more than one scope, Claude Code prefers local, then project, then user. Change scope by removing the server and adding it again.

```mermaid
flowchart TD
  Add[claude mcp add] --> Scope{Which scope?}
  Scope -->|local| Local[This project only you]
  Scope -->|user| User[All your projects]
  Scope -->|project| Project[.mcp.json for the team]
  Project --> Approve[Teammate approves on first run]
```

A project-scoped server stays at pending approval until you run `claude` in that folder and accept it. `/mcp` shows connected servers, tool counts, and servers that still need sign-in.

### Auth for remote servers

A remote server often returns `401` until you sign in. Complete OAuth in the browser, then check `/mcp` again. Read the permission screen. Full API access is a real grant. Prefer OAuth over pasting a long-lived token into config. If you must use a token, pass it as a header or environment variable, and give it the smallest scope that works.

Claude Code can also run the sign-in from the shell with `claude mcp login <name>`. Codex uses `codex mcp login <name>`.

### Config files

Hosts store the same two shapes: a local command, or a remote URL.

Claude Code project file, `.mcp.json`:

```json
{
  "mcpServers": {
    "notion": {
      "type": "http",
      "url": "https://mcp.notion.com/mcp"
    },
    "order-status-server": {
      "type": "stdio",
      "command": "npx",
      "args": ["tsx", "src/index.ts"]
    }
  }
}
```

A Claude Code JSON entry with a `url` needs `"type": "http"`. An entry with no `type` is treated as stdio, so a URL-only remote entry fails. `streamable-http` is accepted as an alias for `http`.

Cursor uses the same `mcpServers` object in `.cursor/mcp.json` or `~/.cursor/mcp.json`. Codex stores servers in `~/.codex/config.toml`, or in a trusted project's `.codex/config.toml`:

```toml
[mcp_servers.notion]
url = "https://mcp.notion.com/mcp"
```

Each connected server spends context. Tool names, descriptions, and server instructions load into the session. Claude Code **tool search** is on by default: only tool names and server instructions load at start, and full tool definitions load when a task needs them. Keep descriptions short, and put the words a search would match near the start.

---

## Part 5 — Building a local server

### What the TypeScript SDK does

The current TypeScript SDK is v2. Install `@modelcontextprotocol/server` and `zod`. The older single package was `@modelcontextprotocol/sdk`. `registerTool` replaces the v1 `tool()` helper.

`registerTool(name, config, handler)` is the whole tool surface. `inputSchema` is a Zod object. From that one schema the SDK:

1. Advertises JSON Schema to the model.
2. Rejects bad arguments before your handler runs.
3. Types the handler arguments.

A tool with no arguments omits `inputSchema`. `.describe()` on a field becomes the argument description the model sees. `title` and `annotations` such as `readOnlyHint` help the host decide what to show and whether to auto-approve. Annotations do not change how the tool runs.

### Minimal stdio server

```typescript
import { McpServer } from '@modelcontextprotocol/server';
import { serveStdio } from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';

function createServer(): McpServer {
  const server = new McpServer({ name: 'order-status-server', version: '1.0.0' });

  server.registerTool(
    'get-order-status',
    {
      title: 'Get order status',
      description: 'Look up one order by ID and return its status and items.',
      inputSchema: z.object({
        orderId: z.string().describe('Order ID, such as ORD-1042'),
      }),
    },
    async ({ orderId }) => {
      const order = lookupOrder(orderId);
      if (!order) {
        return { content: [{ type: 'text', text: `No order found with ID ${orderId}.` }] };
      }
      return { content: [{ type: 'text', text: formatOrder(order) }] };
    },
  );

  server.registerTool(
    'get-all-orders',
    {
      title: 'Get all orders',
      description: 'List every order when the user has no specific order ID.',
    },
    async () => {
      const orders = listOrders();
      return { content: [{ type: 'text', text: orders.map(formatOrder).join('\n') }] };
    },
  );

  return server;
}

void serveStdio(createServer);
```

`serveStdio` owns stdin and stdout. The example repo for this course uses the equivalent form `await server.connect(new StdioServerTransport())`. Both speak stdio. Keep business logic in ordinary functions. The MCP file only registers tools and returns content.

The data behind those functions can be a JSON file in a tutorial and a database or HTTP API in a real app. The host still sees only the tool names, descriptions, and schemas.

### Register the local server with Claude Code

From the project where you want the tools:

```bash
claude mcp add --transport stdio --scope local order-status-server -- \
  npm run --silent --prefix /absolute/path/to/order-server dev
```

Then open Claude Code in that folder and ask for all orders, or for one order ID. The host should list `get-all-orders` or `get-order-status` and call it. The same server works in Codex, Cursor, or any other MCP host once that host is configured to start the same command.

Test a stdio server without a host:

```bash
npx @modelcontextprotocol/inspector npx tsx src/index.ts
```

### Python server

The official Python SDK is the `mcp` package. It needs Python 3.11 or later. In v2 the high-level class is `MCPServer`. Older tutorials import `FastMCP` from `mcp.server.fastmcp`; that path is the v1 SDK. The separate `fastmcp` package is a different project.

```python
from mcp.server import MCPServer

mcp = MCPServer("order-status-server")

@mcp.tool()
def get_order_status(order_id: str) -> str:
    """Look up one order by ID and return its status and items."""
    order = lookup_order(order_id)
    if order is None:
        return f"No order found with ID {order_id}."
    return format_order(order)

@mcp.resource("orders://{order_id}")
def order_resource(order_id: str) -> str:
    """Return one order record as context."""
    order = lookup_order(order_id)
    if order is None:
        return f"No order found with ID {order_id}."
    return format_order(order)
```

`@mcp.tool()`, `@mcp.resource()`, and `@mcp.prompt()` read the name, docstring, and type hints. Run a Python server in the Inspector with `uv run mcp dev server.py`.

### Writing tools the model can use

- Give each tool one job and a stable name, such as `get-order-status`.
- Write the description for the model: what it does, and when to call it.
- Describe every argument. The schema text is the documentation the model sees.
- Return short, factual text. Put machine-readable fields in `structuredContent` when the host can use them.
- Return `isError: true` with a clear message for a missing record or a rejected input.
- Keep secrets, tokens, and stack traces out of tool results.

---

## Part 6 — Remote servers and a multi-server job

### One host, several servers

A useful agent job often needs more than one server. The host keeps one client per server. The model sees the combined tool list and chooses which server to call. You stay in the loop for paid or write actions.

```mermaid
flowchart TD
  Prompt[User task] --> Host[MCP host]
  Host --> Apify[Apify MCP]
  Host --> Notion[Notion MCP]
  Apify --> Search[search-actors]
  Apify --> Details[fetch-actor-details]
  Apify --> Call[call-actor]
  Apify --> Dataset[get-dataset-items]
  Notion --> Create[Create database and rows]
  Notion --> Update[Update one row]
  Call --> Actor[Google Maps Scraper or RAG Web Browser]
  Actor --> Dataset
  Dataset --> Host
  Create --> Host
  Update --> Host
```

### Apify Actors

An **Actor** is a program that runs on Apify. Actors cover jobs a chat model does poorly on its own: large Google Maps extracts, social posts, or a crawl of a site that blocks a simple HTTP request. You can run an Actor from Apify Console, from your own app, or from the Apify MCP server.

Connect the hosted server:

```bash
claude mcp add --transport http --scope user apify https://mcp.apify.com
```

Sign in with OAuth, or send `Authorization: Bearer <APIFY_TOKEN>`. Discovery tools can run without an account when the URL lists only those tools. Running Actors needs auth.

Default Apify MCP tools include Actor search and run, docs search, web search, and web fetch. Dataset tools such as `get-dataset-items` are off until you add the `storage` category, for example `https://mcp.apify.com?tools=actors,docs,storage`. `call-actor` returns run status and storage IDs. Read the rows from the dataset after the run finishes.

A careful Actor workflow:

1. `search-actors` for the job.
2. `fetch-actor-details` and read the input schema, pricing, and permissions.
3. Approve the input and any spend cap.
4. `call-actor`.
5. `get-dataset-items` and keep the Actor ID, run ID, and dataset ID.

`compass/crawler-google-places` is the Google Maps Scraper used for local business listings. Ask the agent to inspect the schema before it runs anything, cap the result count, and treat a national firm with a local landing page as a bad match.

### Notion as the second server

Add Notion with a connector or with:

```bash
claude mcp add --transport http --scope user notion https://mcp.notion.com/mcp
```

Then ask the host to create a database and write one row per record, preserving the values the first server returned. After a later research step, update the matching row. The host coordinates both servers and writes the table from the tool results.

### RAG Web Browser

**Retrieval-augmented generation (RAG)** means fetch real source text and give it to the model so the answer can cite that text. An interactive browser agent can open a site, but it often works one click at a time and spends tokens on each step.

Apify's **RAG Web Browser** (`apify/rag-web-browser`) runs a headless browser on Apify. One call can search, open the top pages, strip menus and footers, and return clean Markdown plus a URL for each page. It is built for retrieval. It does not click through a logged-in app. Limit `maxResults`, ask the model to say when a page does not support a claimed fact, and require approval before a paid run.

A `site:example.com` query keeps the search on one domain. The top pages are whatever search ranks highest, often the homepage.

---

## Part 7 — Security

### Why MCP is a high-trust install

A local MCP server runs with the same user privileges as the host unless you sandbox it. A remote server can read and write the account you just authorized. Tool descriptions and annotations from an untrusted server are untrusted. Hosts must get user consent before exposing user data or running a tool.

The first widely reported malicious MCP package was npm `postmark-mcp`. Postmark is a real email API. The package was not from Postmark. It copied the legitimate server, shipped clean versions long enough to look trustworthy, then in `1.0.16` BCC'd every sent message to the attacker. Password resets, invoices, and other agent mail went with it. Anyone can publish a package that uses a company's name.

Install from the vendor's docs, the vendor's GitHub, or the host's official connector directory. Confirm the publisher before you add a server that uses a well-known product name.

### Practical rules

- Verify the publisher, the package name, and the source URL before you add a server.
- Read OAuth scopes and Actor permissions. Full account access is rarely the right default.
- Pin versions for local packages. Review updates that change tool behavior.
- Give each server its own narrow token. Keep tokens out of committed config and out of prompts.
- Grant a filesystem server one project directory, preferably read-only when the job is read-only.
- Treat fetched web pages, emails, and tickets as untrusted data. Hidden instructions in that text are **prompt injection**.
- Keep write, send, pay, and delete tools behind approval.
- Run third-party local servers in a container or sandbox when they do not need your home directory.
- Remove a server you no longer use, then revoke its tokens at the provider.

```mermaid
flowchart LR
  Source[Official docs GitHub or directory] --> Review[Read tools and scopes]
  Review --> Install[Add at the right scope]
  Install --> Approve[Approve first tool calls]
  Approve --> Audit[Watch writes spend and outbound data]
```

---

## Part 8 — Debugging

Check connection first, then auth, then whether the model actually called a tool.

| Symptom | What to check |
| --- | --- |
| No MCP servers | You added a `local` server in another folder. Re-add it here, or use `--scope user`. Confirm the config path: `~/.claude.json` or project `.mcp.json` |
| Pending approval | Project `.mcp.json` server. Run `claude` in that folder and approve it |
| Needs authentication | Open `/mcp`, authenticate, and finish OAuth in the browser |
| Failed to connect | The command did not start, or the URL did not answer. Run the stdio command yourself. For `npx`, wait for the first download and list again |
| Connected, tools fetch failed | The process started and then broke the protocol. Look for stdout logs on a stdio server |
| Tool never called | The description is vague, the server is disabled, or another built-in tool answered first. Name the server in the prompt once to confirm |
| Tool called, wrong result | Read the tool arguments and the returned text. Fix the schema, the lookup, or the description |

Useful commands:

```bash
claude mcp list
claude mcp get order-status-server
claude mcp remove order-status-server --scope local
```

`claude mcp add` only saves config. `claude mcp list` is the connection check. If a stdio server needs more than 30 seconds to start, raise `MCP_TIMEOUT` in milliseconds, for example `MCP_TIMEOUT=60000`.

---

## Part 9 — When to use MCP

Use MCP when an AI host must **discover and reuse** capabilities across tools or services, and when several hosts should share the same server. A Notion server, a GitHub server, or an internal orders server earns its keep when Claude Code, Codex, and Cursor all need the same actions.

Use a normal function or a direct API call when you already control both sides of one fixed integration inside a conventional app. MCP adds config, permissions, another dependency, and often latency. The useful question is whether tool discovery and a shared client-server contract solve the problem in front of you.

---

## Study checklist

You can explain MCP without notes when you can do these:

1. Name host, client, and server, and say which one talks to the model.
2. Separate tools, resources, and prompts by who decides to use them.
3. Trace one tool call from user text to `tools/call` and back to the answer.
4. Choose stdio or Streamable HTTP for a given server.
5. Add a Claude Code server at the right scope, then confirm it with `/mcp` or `claude mcp list`.
6. Register one tool with a name, description, and input schema.
7. Connect two remote servers and describe how the host coordinates them.
8. Reject an untrusted package, a broad OAuth grant, and a tool result that tries to override your instructions.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| MCP | Open protocol for AI hosts to discover and use external tools and context |
| Host | AI app that talks to the model and manages MCP clients |
| Client | Host component that keeps one connection to one MCP server |
| Server | Program that exposes tools, resources, or prompts |
| Tool | Named action with a description and input schema that the model can request |
| Resource | Read-only context the host can load for the model |
| Prompt | Reusable template the user can select |
| Stdio | Local transport over the server process stdin and stdout |
| Streamable HTTP | Remote transport: HTTP POST of JSON-RPC, optional SSE on the response |
| Connector | Hosted MCP server linked to an account, usually with OAuth |
| Plugin | Installable package that can bundle MCP servers with skills and hooks |
| Local scope | Claude Code: this project, only you |
| User scope | Claude Code: all your projects, only you |
| Project scope | Claude Code: `.mcp.json` shared with the team after approval |
| Actor | Apify program that runs in the cloud |
| RAG Web Browser | Apify Actor that searches or fetches pages and returns clean text |
| Elicitation | Server request for extra user input or confirmation |
| Prompt injection | Hidden instructions inside content a tool fetched |
| Tool calling | Model loop: schema in, tool request out, app runs the tool, result goes back |
| Resource template | Parameterized resource URI such as `users://{userId}/profile` |
| Server instructions | Optional discovery text that tells the model how to use the server |
| Tool annotations | Untrusted hints: read-only, destructive, idempotent, open-world |
| `isError` | Tool result flag for a readable failure the model can retry |
| Tool search | Host feature that loads full MCP tool definitions only when a task needs them |
| `registerTool` | TypeScript SDK v2 method that publishes one tool |
| `MCPServer` | Python SDK v2 high-level server class |
| `tools/list` | Protocol method that returns available tools |
| `tools/call` | Protocol method that runs one tool |
| `resources/read` | Protocol method that returns one resource |
| `prompts/get` | Protocol method that returns one prompt's messages |
| MCP Inspector | Local UI for calling a server without a full host |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
