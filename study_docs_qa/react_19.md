# React 19 — Senior Interview Q&A

Fast-reference questions and answers for a React 19 interview, focused on what changed after React 18.
**Actions and forms → use and Suspense → Server Components and cache → refs, Context, and resources → upgrade breaks and legacy code → 19.2 and 19.3 → React Compiler → interview traps.**

---

## How to use this file

Speak the first two sentences. Draw the diagram or walk the code when the interviewer asks you to go deeper. Assume you already know hooks, rendering, and React 18 concurrent features. This file covers the React 19 line: 19.0 in December 2024, then 19.1, 19.2, and 19.3. Current docs target React 19.3.

---

## Part 1 — What React 19 adds

### The shift from React 18

**Question: What is the main change from React 18 to React 19?**
React 18 made concurrent rendering the default: automatic batching, Transitions, and streaming SSR. React 19 builds product APIs on that foundation. **Actions** treat an async mutation as a Transition. Forms can take a function. `use` reads a promise or Context during render. Server Components and Server Functions are stable in React itself. Refs, Context, metadata, and stylesheets also get simpler APIs.

```mermaid
flowchart LR
  R18[React 18 concurrent rendering] --> Actions[Actions and form actions]
  R18 --> UseApi[use for promises and Context]
  R18 --> RSC[Server Components and Server Functions]
  R18 --> Dom[refs Context metadata stylesheets]
  Actions --> Later[19.2 Activity and useEffectEvent]
  Later --> R193[19.3 ViewTransition Fragment refs browser]
```

**Question: Does upgrading to React 19 require rewriting a React 18 app?**
Most React 18 apps upgrade after fixing deprecated APIs. React 18.3 exists as a bridge: it matches 18.2 and warns about APIs that React 19 removes. The new JSX transform is required. `createRoot` and `hydrateRoot` stay the entry points. New features are opt-in. You adopt Actions, `use`, or Server Components when the app needs them.

**Question: What stayed the same from React 18?**
Components still render from props and state. Hooks still follow the Rules of Hooks. `useTransition`, `useDeferredValue`, Suspense, and Strict Mode remain. Concurrent rendering is still the model. React 19 adds ways to express mutations, data reads, and document resources on top of that model.

**Question: Which React 18 features are often mistaken for React 19?**
Automatic batching, `startTransition` for sync updates, `useDeferredValue`, streaming SSR with `renderToPipeableStream`, and `hydrateRoot` shipped in React 18. React 19 adds **async** Transitions, Actions, form functions, `use`, stable Server Components, and the resource APIs. In an interview, name the version that introduced the feature.

**Question: What does React 19 not include?**
React 19 does not ship a router, a cross-request data cache, authentication, or a replacement for `useState`. Those stay in the framework or in your app. `"use cache"` is a Next.js directive. React's own directives are `"use client"` and `"use server"`.

---

## Part 2 — Actions and forms

### Actions

**Question: What is an Action in React 19?**
An **Action** is an async function that React runs inside a Transition. By convention, functions that use async Transitions are called Actions. React sets pending state at the start, keeps the current UI interactive, and clears pending when the final update commits. Errors can surface through an Error Boundary. Optimistic updates can revert if the Action fails.

```javascript
const [isPending, startTransition] = useTransition();

function handleSubmit() {
  startTransition(async () => {
    const error = await updateName(name);
    if (error) {
      setError(error);
      return;
    }
    redirect("/profile");
  });
}
```

```mermaid
sequenceDiagram
  participant User as User
  participant UI as Current UI
  participant Action as Action
  participant Server as Mutation
  User->>UI: submit
  UI->>Action: startTransition async
  Action->>UI: isPending true
  Action->>Server: request
  Server-->>Action: result or error
  Action->>UI: commit new state, isPending false
```

**Question: How did React 18 handle the same mutation?**
A React 18 form usually kept `isPending`, `error`, and the request in `useState` and `onSubmit`. You set pending true, awaited the request, then set pending false and handled the error yourself. React 19 can own that pending flag through `useTransition`, `useActionState`, or a form `action`.

**Question: What is `useActionState`?**
`useActionState(reducerAction, initialState, permalink?)` stores the result of an Action. It returns `[state, dispatchAction, isPending]`. The reducer receives the previous state, then the payload you pass to `dispatchAction`. Call `dispatchAction` from an Action: wrap it in `startTransition`, or pass it to a form `action`. React queues multiple dispatches and runs them in order. Each call sees the previous return value.

```javascript
const [error, submitAction, isPending] = useActionState(
  async (previousState, formData) => {
    const error = await updateName(formData.get("name"));
    return error ?? null;
  },
  null,
);
```

**Question: What was `useFormState`?**
`ReactDOM.useFormState` was the Canary name. React 19 renamed it to `useActionState` and deprecated `useFormState`. Use `useActionState` from `react`.

**Question: Why must state updates after `await` sit in another `startTransition`?**
React marks updates that happen synchronously inside `startTransition`. After `await`, JavaScript has left that scope, so a later `setState` is a normal update unless you wrap it again. This is a current limitation. `useActionState` and form `action` functions avoid most of that bookkeeping.

```javascript
startTransition(async () => {
  const saved = await updateQuantity(next);
  startTransition(() => {
    setQuantity(saved);
  });
});
```

**Question: Why can a raw async Transition reorder updates?**
If the user clicks twice, two async Transitions can finish out of order. `useActionState` queues dispatches and runs them one after another, so each Action sees the previous result. Prefer `useActionState` or a form `action` when order matters.

**Question: Should an Action throw or return a validation error?**
Return an expected validation error, such as "Name is required," and store it in `useActionState`. Throw when the failure is unexpected, so the nearest Error Boundary can take over. A thrown Action error also cancels queued `useActionState` work.

**Question: What does the optional `permalink` argument do?**
`permalink` is for Server Components and progressive enhancement. If the Action is a Server Function and the form is submitted before JavaScript loads, the browser navigates to that URL. The destination page must render the same form component, with the same Action and permalink, so React can pass the returned state through. After the page is interactive, `permalink` has no effect.

### Forms

**Question: What changed on `<form>` in React 19?**
`<form action={fn}>` can take a function. React calls it with `FormData`, runs it as an Action, and resets uncontrolled fields after success. `<button formAction={fn}>` and submit inputs can override the form action. A function `action` uses `POST` even if `method` says otherwise. `onSubmit` still works. Starting in React 19, `action` is the preferred submit API.

```javascript
async function save(formData) {
  await updateName(formData.get("name"));
}

<form action={save}>
  <input name="name" />
  <button type="submit">Save</button>
</form>
```

**Question: What is `useFormStatus`?**
`useFormStatus` from `react-dom` reads the parent form's last submission, the way a child reads Context. It returns `{ pending, data, method, action }`. Call it in a component rendered inside the `<form>`. A component that renders the `<form>` itself always sees `pending: false`.

```javascript
import { useFormStatus } from "react-dom";

function Submit() {
  const { pending } = useFormStatus();
  return <button disabled={pending}>{pending ? "Saving..." : "Save"}</button>;
}
```

**Question: When does a form reset after an Action?**
When a function `action` succeeds, React resets uncontrolled fields. Controlled inputs keep the value you pass in `value`. If you handle submit yourself, call `requestFormReset` to get the same reset. To keep submitted values, control the fields or restore them from the Action result.

### Optimistic UI

**Question: What is `useOptimistic`?**
`useOptimistic(value, reducer?)` returns `[optimisticState, setOptimistic]`. While no Action is pending, `optimisticState` equals `value`. Inside an Action, `setOptimistic` shows the expected result immediately. When the Action finishes or fails, React returns to the real `value`. Call the setter inside an Action. A call outside an Action warns, and the optimistic value only flashes.

```javascript
const [optimisticName, setOptimisticName] = useOptimistic(currentName);

async function submitAction(formData) {
  const newName = formData.get("name");
  setOptimisticName(newName);
  const updatedName = await updateName(newName);
  onUpdateName(updatedName);
}
```

```mermaid
flowchart TD
  Start[User submits] --> Optimistic[Show optimistic value]
  Optimistic --> Request[Run Action]
  Request -->|success| Real[Commit real value]
  Request -->|failure| Revert[Revert to previous value]
```

**Question: How do Actions, `useActionState`, and `useOptimistic` fit together?**
The form `action` starts the mutation. `useActionState` keeps the returned error or result and the pending flag. `useOptimistic` paints the expected UI during the wait. If the Action throws, the nearest Error Boundary can show, and the optimistic value reverts.

---

## Part 3 — `use`, Suspense, and deferred values

### The `use` API

**Question: What is `use` in React 19?**
`use` reads a resource during render. `use(promise)` suspends until the promise fulfills and returns the value. `use(Context)` reads Context. `use` must run in a Component or a Hook. Unlike a Hook, it can run after an early return, inside a condition, or inside a loop.

```javascript
import { use, Suspense } from "react";

function Comments({ commentsPromise }) {
  const comments = use(commentsPromise);
  return comments.map((comment) => <p key={comment.id}>{comment.text}</p>);
}

function Page({ commentsPromise }) {
  return (
    <Suspense fallback={<p>Loading...</p>}>
      <Comments commentsPromise={commentsPromise} />
    </Suspense>
  );
}
```

```mermaid
flowchart TD
  Render[Component calls use promise] --> Pending{Promise settled?}
  Pending -->|pending| Suspend[Suspend]
  Suspend --> Fallback[Nearest Suspense fallback]
  Pending -->|fulfilled| Value[Return value and render]
  Pending -->|rejected| Boundary[Nearest Error Boundary]
```

**Question: Why must a promise passed to `use` be cached?**
`use` needs the same promise instance across re-renders. A promise created during render is a new instance every time, so the component suspends again. Create the promise in a Server Component, a cache, or a Suspense-ready library, then pass it down. React warns when a Client Component suspends on an uncached promise.

**Question: Why can `use` not sit inside `try`/`catch`?**
`use` throws internally to talk to Suspense and Error Boundaries. A `try`/`catch` would swallow that throw. Catch a rejected promise with an Error Boundary around the component that calls `use`.

**Question: When do you use `use(Context)` instead of `useContext`?**
Use `use(Context)` when the read must happen after a condition or an early return. `useContext` is a Hook, so it must run unconditionally at the top level. Both read the same Context value.

**Question: How does a Server Component pass data to a Client Component with `use`?**
`await` the data the page needs immediately. Start a slower promise on the server, pass that promise to a Client Component, and let the client call `use(promise)` under Suspense. The resolved value must be serializable. Client Components cannot be `async` functions. They unwrap promises with `use`.

### Suspense and `useDeferredValue`

**Question: How did Suspense change in React 19?**
When a component suspends, React 19 commits the nearest fallback immediately. Then it renders the suspended siblings to pre-warm lazy requests. In earlier versions, React rendered those siblings first and committed the fallback later. Fallbacks appear sooner, and the rest of the tree still starts loading.

**Question: What is new on `useDeferredValue`?**
React 19 adds an optional `initialValue`. On the first render, `useDeferredValue(value, initialValue)` returns `initialValue`, then schedules a background render with the real value. Use it when the first paint should stay cheap, such as an empty search result list.

```javascript
const deferredQuery = useDeferredValue(query, "");
```

---

## Part 4 — Server Components and Server Functions

### Server Components

**Question: What is a Server Component?**
A **Server Component** renders ahead of time, before bundling, in an environment separate from the client app. That environment can be a build on CI or a request on a web server. Server Components can be `async`, read a database or the filesystem, and pass serializable props or JSX to Client Components. Their source and server-only libraries stay out of the client bundle.

```mermaid
flowchart LR
  Request[Request or build] --> SC[Server Component]
  SC --> Data[Database or filesystem]
  SC --> Payload[Rendered output and Client references]
  Payload --> Browser[Browser]
  Browser --> CC[Client Component hydrates]
```

**Question: How is a Server Component different from SSR?**
SSR renders Client Components to HTML on a server so the browser can paint sooner, then hydrates them. A Server Component never ships its component code to the browser. SSR can still wrap a Server Component tree to produce the first HTML. The two techniques work together.

**Question: Is there a `"use server"` directive for Server Components?**
There is no directive for Server Components. `"use server"` marks a **Server Function**. `"use client"` marks a Client Component boundary. A file with neither directive is a Server Component in a framework that supports them.

**Question: How do you add interactivity to a Server Component?**
Import a Client Component marked with `"use client"`. Pass serializable props, or pass Server Component output as `children`. The Client Component can use state, effects, and event handlers. The Server Component cannot use `useState` or browser APIs.

**Question: Can a Server Component render Context?**
A Server Component cannot create Context. It can render a Context imported from a `"use client"` module. In React 19.3 it can render `<UserContext value={user}>` directly. Client Components under that provider read the value with `use` or `useContext`.

**Question: What can you pass from a Server Component to a Client Component?**
Pass serializable values: primitives, `Date`, `Map`, `Set`, plain objects, arrays, promises of serializable values, JSX, and Server Functions. Class instances, ordinary functions, and unregistered symbols cannot cross the boundary.

**Question: What does `"use client"` mark?**
`"use client"` marks a module boundary, not a single render. The file and its client-side imports become client code. Put the directive at the top of the file, above imports. A component with no directive can still run on the client if a Client Component imports it. Server Components are the default in a framework that supports them.

```mermaid
flowchart TD
  App[App Server Component] --> Fancy[FancyText Server usage]
  App --> Gen[InspirationGenerator use client]
  App --> Copy[Copyright Server Component]
  Gen --> ChildFancy[FancyText Client usage]
  Copy -->|passed as children| Gen
```

**Question: Can a Client Component import a Server Component?**
A Client Component module cannot import a Server Component module and render it. The client bundle cannot include server-only code. A Client Component can still show Server Component output when a parent Server Component passes that output as `children` or another JSX prop. The Server Component runs first, then the Client Component receives the already rendered result.

**Question: Which libraries need `"use client"`?**
A library that uses state, most hooks, `createContext`, `memo`, `forwardRef`, `startTransition`, or browser APIs must run on the client. `use` and `useId` can run on the server. If a library has not added `"use client"`, wrap it in your own Client Component before importing it from a Server Component.

**Question: What is `cache()` in React 19?**
`cache(fn)` memoizes a function for one server request. Server Components that call the same cached function with the same arguments share one result. The cache clears on the next request. Define the cached function in a module, outside the component. Calling `cache(fn)` inside render creates a new cache every time. `useMemo` caches inside one Client Component. `memo` skips a re-render when props are unchanged.

```javascript
import { cache } from "react";

export const getUser = cache(async (id) => {
  return db.users.get(id);
});
```

**Question: How do you preload data in a Server Component?**
Call the cached fetch without awaiting it, do other work, then await the same cached function later. The first call starts the request. The second call reuses the same promise. This cuts waterfalls when a parent can start a fetch before a child needs the data.

### Server Functions

**Question: What is a Server Function?**
A **Server Function** is an async function marked with `"use server"`. The framework gives the client a reference. When the client calls that reference, React sends a request, runs the function on the server, and returns the result. Until September 2024 the docs called all Server Functions Server Actions. A Server Function used as an Action is a Server Action. Other Server Functions can serve reads or other server work.

```javascript
"use server";

export async function updateName(formData) {
  const name = formData.get("name");
  await db.users.updateName(name);
}
```

```mermaid
sequenceDiagram
  participant Client as Client Component
  participant Ref as Server Function reference
  participant Server as Server
  Client->>Ref: call updateName(formData)
  Ref->>Server: POST with arguments
  Server->>Server: run use server function
  Server-->>Client: serialized result
```

**Question: How do you pass extra arguments to a Server Function on a form?**
In a Server Component, call `bind` on the Server Function and pass the bound function to `action`. Pass `null` as the first `bind` argument. Later bound arguments arrive before the `FormData` React appends on submit.

**Question: What security rule applies to Server Functions?**
A Server Function is a public endpoint. Authenticate the caller, authorize the mutation, and validate every argument, including `FormData`. The client can call the reference with any payload. Treat it like an HTTP handler. Arguments must be serializable. JSX, DOM events, and ordinary functions cannot be sent.

**Question: Why are Server Functions a poor default for data fetching?**
React designs Server Functions for mutations. Frameworks typically run them one at a time and do not cache the return value. Read data in a Server Component, a route loader, or a cached `fetch`. Call a Server Function from a Transition when the user changes something.

**Question: What are the experimental taint APIs?**
`experimental_taintObjectReference` and `experimental_taintUniqueValue` can block a specific object or secret from being passed to the client. They are experimental, not part of stable React 19. Cloning or deriving a new value bypasses the taint. Use them as one layer, and still keep secrets off Client Component props.

**Question: Can a form with a Server Function work before JavaScript loads?**
Yes. A `<form action={serverFunction}>` can submit before hydration. React runs the Server Function and can show the result. `useActionState` with a permalink supports that progressive path. After JavaScript loads, the same form uses the client runtime.

**Question: Are Server Component bundler APIs stable across React 19 minors?**
The Server Component and Server Function features for app code are stable in React 19. The APIs a bundler or framework uses to implement them do not follow semver and can change between 19.x minors. App developers use a framework. Framework authors pin React versions.

---

## Part 5 — Refs, Context, and document resources

### Refs and Context

**Question: How do refs work on function components in React 19?**
A function component can take `ref` as a normal prop. New components can skip `forwardRef`. React plans to deprecate `forwardRef` in a future version. Class components still receive refs as instance references, not as props.

```javascript
function MyInput({ placeholder, ref }) {
  return <input placeholder={placeholder} ref={ref} />;
}
```

**Question: What is a ref cleanup function?**
A ref callback can return a cleanup function. React calls that cleanup when the node is removed. If the callback returns a cleanup, React no longer calls the ref with `null` on unmount. TypeScript rejects any other return value, so write `ref={(node) => { instance = node; }}` with braces.

```javascript
<input
  ref={(node) => {
    if (!node) return;
    node.focus();
    return () => {
      // cleanup when the input leaves the DOM
    };
  }}
/>
```

**Question: What changed for Context providers?**
In React 19 you can render `<ThemeContext value={theme}>` instead of `<ThemeContext.Provider value={theme}>`. New providers should use the short form. React plans to deprecate `Context.Provider` later.

### Metadata, stylesheets, scripts, and preload

**Question: How does React 19 handle document metadata?**
Render `<title>`, `<meta>`, and `<link>` from any component. React hoists them into `<head>`. This works in client apps, streaming SSR, and Server Components. A route-level metadata library can still override defaults. React's built-in hoist is the primitive those libraries can use.

```javascript
function BlogPost({ post }) {
  return (
    <>
      <title>{post.title}</title>
      <meta name="description" content={post.excerpt} />
      <article>{post.body}</article>
    </>
  );
}
```

**Question: How do stylesheets work with `precedence`?**
Give a stylesheet a `precedence`. React inserts it in that order, loads an external sheet before revealing content that depends on it, and deduplicates the same sheet if several components render it. During SSR the sheet goes in `<head>` so the browser can avoid an unstyled paint.

**Question: What changed for scripts and resource loading?**
An async `<script src="...">` can render next to the component that needs it. React loads and executes that script once. `react-dom` also exports `prefetchDNS`, `preconnect`, `preload`, and `preinit` so you can hint fonts, styles, and scripts before a navigation.

**Question: What improved for custom elements?**
React 19 passes custom-element props as properties on the client when the instance has that property, and as attributes otherwise. During SSR, primitive props and `true` become attributes. Objects, functions, symbols, and `false` are omitted from the HTML.

**Question: When does a stylesheet suspend?**
A `<link rel="stylesheet" precedence="...">` suspends the component until the sheet loads. React hoists it to `<head>`, orders it by `precedence`, and deduplicates the same `href`. Omit `precedence`, or add `onLoad`, `onError`, or `disabled`, and React treats it as a normal link with no special hoist or suspend behavior.

### Server rendering APIs

**Question: Which server render API should you use in React 19?**
Use a streaming SSR API when HTML should arrive as data resolves: `renderToPipeableStream` on Node, `renderToReadableStream` on Web Streams. Use `prerender` or `prerenderToNodeStream` for static HTML that waits for Suspense data. `renderToString` still exists, returns immediately, and writes the Suspense fallback if a component suspends. Prefer the streaming or prerender APIs for new work.

```mermaid
flowchart TD
  Need{What HTML do you need?}
  Need -->|stream as data loads| Stream[renderToPipeableStream or renderToReadableStream]
  Need -->|full static page| Static[prerender or prerenderToNodeStream]
  Need -->|legacy string, no wait| Legacy[renderToString]
  Stream --> Hydrate[hydrateRoot]
  Static --> Hydrate
  Legacy --> Hydrate
```

**Question: How does `prerender` differ from streaming SSR?**
`prerender` waits for data, including content behind Suspense, then resolves with HTML. It can abort and later `resume` for Partial Pre-rendering. Streaming SSR sends the shell first and fills fallbacks as each boundary resolves. Both hydrate on the client with `hydrateRoot`.

---

## Part 6 — Upgrade breaks and notable behavior

### Removed and deprecated APIs

**Question: Which React 18 APIs does React 19 remove?**
React 19 removes APIs that were already deprecated:

- `ReactDOM.render`, `ReactDOM.hydrate`, and `unmountComponentAtNode`. Use `createRoot`, `hydrateRoot`, and `root.unmount()`.
- `findDOMNode`. Use a ref.
- Function `propTypes` and `defaultProps`. Use TypeScript and default parameters. Class `defaultProps` still work.
- Legacy Context (`contextTypes`, `getChildContext`).
- String refs and `React.createFactory`.
- Module-pattern factories.
- `react-test-renderer/shallow`. Prefer Testing Library.

**Question: What is deprecated in React 19?**
`element.ref` is deprecated because `ref` is now a prop. Read `element.props.ref`. `react-test-renderer` logs a deprecation warning. `useFormState` is deprecated in favor of `useActionState`.

**Question: Which React 18 patterns still work in React 19?**
`forwardRef`, `<Context.Provider>`, class components, `onSubmit`, `useContext`, and `ReactDOM.createRoot` still work. New code can take `ref` as a prop and render `<Context value={...}>`. Keep `forwardRef` until you touch the component, or run the React 19 codemod. Class components still support `defaultProps`.

**Question: How do you migrate common legacy snippets?**
Replace `ReactDOM.render(<App />, node)` with `createRoot(node).render(<App />)`. Replace `findDOMNode(this)` with a ref. Replace function `defaultProps` with default parameters. Replace `react-helmet` only when native `<title>` and `<meta>` cover the case. Import `act` from `react`, not from `react-dom/test-utils`.

```javascript
// React 18 legacy
import { render } from "react-dom";
render(<App />, document.getElementById("root"));

// React 19
import { createRoot } from "react-dom/client";
createRoot(document.getElementById("root")).render(<App />);
```

**Question: How does error reporting change?**
React 19 stops rethrowing render errors. Uncaught errors go to `window.reportError`. Caught errors go to `console.error`. `createRoot` and `hydrateRoot` accept `onCaughtError`, `onUncaughtError`, and `onRecoverableError`. If production monitoring depended on the old rethrow, hook those callbacks.

**Question: What hydration and Strict Mode changes matter in an interview?**
Hydration mismatches now log one diff of server vs client HTML. Unexpected tags in `<head>` and `<body>` from extensions are skipped. In Strict Mode, `useMemo` and `useCallback` reuse the first-render result on the second development render. Ref callbacks double-invoke on mount in development, including their cleanups.

**Question: What TypeScript changes break a React 18 codebase?**
`useRef` requires an argument: `useRef(null)` or `useRef(undefined)`. All refs are mutable `RefObject`s. `ReactElement` props default to `unknown` instead of `any`. The global `JSX` namespace moves under the React module. `useReducer` should usually infer types from the reducer, without a `React.Reducer<State, Action>` type argument.

**Question: What else should an upgrader check?**
Enable the modern JSX transform. Replace UMD script tags with an ESM CDN if you load React without a bundler. Update libraries that read React internals. `javascript:` URLs in `src` and `href` now error. Empty `src` or `href` warns, except on anchors.

```mermaid
flowchart TD
  App18[React 18 app] --> Bridge[Upgrade to 18.3 and fix warnings]
  Bridge --> Root[Confirm createRoot and hydrateRoot]
  Root --> Removed[Replace removed APIs]
  Removed --> Types[Update TypeScript types]
  Types --> R19[Install React 19]
  R19 --> Adopt[Adopt Actions use or Server Components as needed]
```

---

## Part 7 — React 19.1, 19.2, and 19.3

### 19.1

**Question: What did React 19.1 add?**
React 19.1 added **Owner Stacks** in development. An Owner Stack names the components that created a given element. It differs from a Component Stack, which shows the parent tree that led to an error. `captureOwnerStack()` returns that string in development during render, Effects, React events, and React error handlers. It returns `null` in production.

### 19.2 Activity and Effect Events

**Question: What is `<Activity>`?**
`<Activity mode="visible" | "hidden">` shows or hides children while keeping their state. Hidden children use `display: none`, unmount Effects, and keep rendering at lower priority. Visible children show again with state restored and Effects remounted. Use it for tabs, sidebars, and screens the user will return to. Conditional render `{show && <Page />}` still fits when you want a full unmount.

```javascript
<Activity mode={tab === "contact" ? "visible" : "hidden"}>
  <Contact />
</Activity>
```

```mermaid
stateDiagram-v2
  [*] --> Visible
  Visible --> Hidden: mode hidden
  Hidden --> Visible: mode visible
  Visible: show UI, mount Effects, normal priority
  Hidden: display none, unmount Effects, keep state, low priority
```

**Question: How is hidden Activity different from unmounting?**
Unmounting destroys state and DOM. Hidden Activity keeps React state and DOM state, such as a textarea draft or video timecode. Effects still clean up, so subscriptions stop. DOM side effects can continue: a `<video>` keeps playing unless an Effect pauses it. Pause media in cleanup, preferably in `useLayoutEffect`, when hiding.

**Question: What is `useEffectEvent`?**
`useEffectEvent` creates an Effect Event: a function that always sees the latest props and state, and that an Effect can call without listing those values as dependencies. Use it for logic that is an event fired from an Effect, such as "show a notification with the current theme when the socket connects." Keep `roomId` in the Effect dependencies so the socket still reconnects when the room changes.

```javascript
const onConnected = useEffectEvent(() => {
  showNotification("Connected!", theme);
});

useEffect(() => {
  const connection = createConnection(roomId);
  connection.on("connected", onConnected);
  connection.connect();
  return () => connection.disconnect();
}, [roomId]);
```

**Question: What are the rules for Effect Events?**
Call `useEffectEvent` at the top level. Call the returned function only from Effects or other Effect Events in the same component. Leave it out of the dependency array. Do not pass it to children or call it during render. Do not use it to hide a real dependency. The function identity changes every render on purpose.

**Question: What is `cacheSignal`?**
`cacheSignal` is for Server Components. Pass it to `fetch` or other abortable work started under `cache()`. React aborts that signal when the cache lifetime ends: render finished, render aborted, or render failed.

**Question: What is Partial Pre-rendering?**
Partial Pre-rendering builds a static shell ahead of time and resumes the rest later. `prerender` can return a `prelude` plus postponed state. Later, `resume` continues to a stream, or `resumeAndPrerender` finishes static HTML. Frameworks use this to serve a CDN shell and fill dynamic content per request.

**Question: What other 19.2 changes are worth naming?**
React 19.2 batches streaming Suspense reveals so server HTML matches client behavior more closely. Node can use Web Streams, and Node Streams remain the faster default. Chrome DevTools gained React Scheduler and Components tracks. The default `useId` prefix became `_r_` so ids work as `view-transition-name` values.

### 19.3 View Transitions, Fragment refs, and `browser`

**Question: What is `<ViewTransition>`?**
`<ViewTransition>` animates enter, exit, update, and shared-element moves with the browser View Transition API. Wrap the UI you want to animate. The animation runs for Transition updates: `startTransition`, a Suspense reveal, or `useDeferredValue`. Urgent updates skip the animation so the UI stays immediate. The default animation is a cross-fade. It currently works in the DOM.

```javascript
{isShowing && (
  <ViewTransition>
    <Video video={video} />
  </ViewTransition>
)}
```

```mermaid
flowchart LR
  Transition[Transition update] --> VT[ViewTransition]
  VT --> Enter[enter]
  VT --> Exit[exit]
  VT --> Update[update]
  VT --> Share[share named pair]
```

**Question: What is `addTransitionType`?**
`addTransitionType("next")` labels the cause of a Transition. A `ViewTransition` can then pick `enter` and `exit` classes from that type, so a carousel can slide right on next and left on previous. Call it inside the same `startTransition` as the state update.

**Question: How should Suspense and View Transitions work together?**
Show fallbacks immediately, with no animation. Animate the change from fallback to content. Content that does not suspend should appear immediately. A common setup is `<ViewTransition update="auto" default="none">` around the Suspense boundary. Wrapping an image or font in `ViewTransition` can also make that resource participate in Suspense, so the boundary waits for data, image, and font together.

**Question: What are Fragment refs?**
In React 19.3 a `<Fragment>` can take a `ref`. The ref holds a `FragmentInstance` for the Fragment's DOM children as a group. It can add listeners, move focus, observe intersection or resize, measure, and scroll into view, without a wrapper element. Use it when a component renders siblings, or when a child library component does not forward a ref.

**Question: What is `use(browser())`?**
`browser()` from `react-dom` lets a component opt out of server rendering. `use(browser())` suspends on the server and continues on the client. Wrap the component in Suspense so the server HTML can show a fallback. Use it for `localStorage`, the device time zone, or other browser-only reads. In a Server Components app, call it from a Client Component. It can sit after a condition, unlike a Hook.

```javascript
import { use } from "react";
import { browser } from "react-dom";

function TimeZone() {
  use(browser());
  const timeZone = new Intl.DateTimeFormat().resolvedOptions().timeZone;
  return <p>{timeZone}</p>;
}
```

**Question: What Trusted Types change landed in 19.3?**
When a page enforces Trusted Types, the browser requires `TrustedHTML` and similar objects at injection sinks. React 19.3 passes those objects through instead of coercing them to strings, so your sanitizer policies can run.

**Question: What 19.3 runtime change affects Transitions?**
React 19.3 renders Transitions independently. A slow Transition no longer holds up an unrelated Transition. Strict Mode also double-invokes Effects during hydration, matching client-rendered roots.

---

## Part 8 — React Compiler

**Question: What is React Compiler?**
**React Compiler** is a build-time tool that memoizes components and hooks automatically. Version 1.0 shipped in October 2025. It works with React 17 and later. On React 17 or 18 you set a compiler target and add `react-compiler-runtime`. It can memoize after an early return, which `useMemo` cannot do. It also checks the Rules of React and reports violations through `eslint-plugin-react-hooks`.

**Question: Should you delete `useMemo` and `useCallback` after enabling the compiler?**
For new code, rely on the compiler and keep `useMemo` or `useCallback` when you need exact control, such as a stable Effect dependency. For existing code, leave manual memoization in place unless you test the removal. Changing memoization can change when an Effect runs.

**Question: How do you adopt the compiler in an existing app?**
Turn on the compiler-powered lint rules first and fix Rules of React breaks. Then enable the compiler on part of the tree or behind a flag. Keep end-to-end tests. If coverage is thin, pin an exact compiler version, because a later compiler can memoize more precisely and expose a hidden mutation bug.

---

## Part 9 — Interview scenarios

**Question: How would you migrate a React 18 form to React 19?**
Replace `onSubmit` plus manual pending state with `<form action={submitAction}>`. Read fields from `FormData`. Put the result and pending flag in `useActionState` if the UI needs them. Put a submit button that reads `useFormStatus` if the button lives in a design-system child. Add `useOptimistic` only when the user should see the result before the server answers. Keep client validation, and still validate on the server.

**Question: How would you explain a hydration mismatch in React 19?**
Read the single diff React logs. Common causes are `Date.now()`, `Math.random()`, locale formatting, `typeof window` branches, and invalid HTML nesting. Render the same output on server and client, or isolate the browser-only part with `use(browser())` and Suspense.

**Question: When would you choose Activity over conditional rendering?**
Choose Activity when the user will come back and you want to keep input state, scroll, or loaded data, or when you want to pre-render the next tab at low priority. Choose unmounting when hidden UI must release DOM resources, or when keeping it alive would leak work. Pause video and audio when Activity hides them.

**Question: When would you still fetch in `useEffect` on React 19?**
Fetch in an Effect when you are in a client-only app with no Suspense cache, or when the request is a subscription. Prefer a framework loader, a Server Component, or a cached promise plus `use` when the data belongs to the render. Activity pre-rendering only sees data read through Suspense, such as `use(promise)`. Data fetched in an Effect does not start during hidden pre-render.

**Question: What would you say if asked whether React 19 replaces Next.js or Remix?**
React 19 ships the primitives: Server Components, Server Functions, Actions, and static prerender APIs. A framework still owns routing, bundling, caching, and deployment. In an interview, separate "what React provides" from "what the framework configures."

**Question: Which React 19 interview traps should you avoid?**
Do not say `"use server"` marks a Server Component. Do not say a Client Component can import a Server Component. Do not say `use` is a Hook. Do not create a promise during Client Component render and pass it to `use`. Do not treat `"use cache"` as a React API. Do not claim taint APIs are stable. Do not say React 19 removed `forwardRef` or `Context.Provider`; those still work and are on a deprecation path.

**Question: How do you explain a Server Component waterfall in an interview?**
A parent that awaits user data, then a child that awaits posts, runs those requests in sequence. Start independent cached fetches together, or preload in the parent with `cache()`. Pass a slower promise to a Client Component and read it with `use` under Suspense so the important content can render first.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Action | Async function React runs inside a Transition, with pending state |
| `useActionState` | Hook that stores an Action result and pending flag |
| `useFormStatus` | Hook that reads the parent form submission status |
| `useOptimistic` | Hook that shows an expected value while an Action is pending |
| `use` | Render-time API that reads a promise or Context |
| Server Component | Component that renders before bundling and stays off the client bundle |
| Server Function | `"use server"` async function the client calls by reference |
| Server Action | Server Function used as an Action |
| `"use client"` | Marks a Client Component boundary |
| `ref` as a prop | Function components receive `ref` without `forwardRef` |
| Context as provider | `<Context value={...}>` replaces `<Context.Provider>` |
| Document metadata | `<title>`, `<meta>`, and `<link>` hoist to `<head>` |
| `cache` | Request-scoped memoization for Server Component fetches and computations |
| `prerender` | Static HTML API that waits for Suspense data |
| `renderToString` | Legacy string render that does not wait for suspended data |
| `<Activity>` | Hide or show UI while keeping state; hidden Effects unmount |
| `useEffectEvent` | Latest-value event function called from an Effect |
| `<ViewTransition>` | Animate Transition updates with the browser View Transition API |
| Fragment ref | Ref on `<Fragment>` that operates on child DOM as a group |
| `browser()` | Resource that suspends on the server and continues in the browser |
| React Compiler | Build-time automatic memoization for components and hooks |
| Owner Stack | Development stack of components that created an element |

---

## Formulas

- **Upgrade path:** React 18.3 warnings → `createRoot` → React 19 → adopt new APIs as needed
- **Form Action:** `<form action={fn}>` receives `FormData` and runs as a Transition
- **Action state:** `const [state, dispatch, isPending] = useActionState(fn, initial)`
- **Optimistic UI:** `const [optimistic, setOptimistic] = useOptimistic(realValue)`
- **Read a promise:** wrap with Suspense, then `const data = use(cachedPromise)`
- **Client boundary:** `"use client"` at the top of an interactive module
- **Server Function:** `"use server"` on an async function or module
- **Activity:** `<Activity mode={visible ? "visible" : "hidden"}>`
- **Effect Event:** create with `useEffectEvent`, call from the Effect, omit from deps
- **Browser-only render:** `<Suspense>` around a Client Component that calls `use(browser())`
- **After await:** wrap later `setState` in another `startTransition`
- **Shared server fetch:** `export const getUser = cache(async (id) => db.users.get(id))`
- **Streaming SSR:** `renderToPipeableStream` on Node, `renderToReadableStream` on Web Streams
- **Static HTML:** `prerender` or `prerenderToNodeStream`

---

*Study aid. Answers match current React 19.3 documentation on react.dev.*
