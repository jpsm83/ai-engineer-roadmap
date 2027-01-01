# Advanced JavaScript — Senior Interview Q&A

Fast-reference questions and answers for a senior JavaScript interview.
**Event loop → promises and async → error handling → closures and this → modules → equality → debounce and throttle → prototypes → memory → advanced techniques → output puzzles.**

---

## How to use this file

Speak the first two sentences. Draw the diagram or walk the code when the interviewer asks you to go deeper. Cover the job first: what the runtime does, when you would use the API, and the failure mode that shows up in production.

---

## Part 1 — Event loop

### Runtime model

**Question: What is the JavaScript event loop?**
The **event loop** is the host mechanism that runs JavaScript on one call stack. It takes a task, runs it to completion, drains the **microtask queue**, then may render or pick the next task. JavaScript itself is single-threaded: one piece of user code runs at a time on a given realm.

```mermaid
flowchart TD
  Start[Start] --> Task[Run one task to completion]
  Task --> Micro[Drain the microtask queue]
  Micro --> Render{Host may render}
  Render --> Idle{More work?}
  Idle -->|yes| Task
  Idle -->|no| Wait[Wait for the next event]
  Wait --> Task
```

**Question: What lives on the call stack, and what lives on the queues?**
The **call stack** holds the functions that are running now. A **task** (also called a macrotask) is queued work such as a script start, a click handler, `setTimeout`, or `setInterval`. A **microtask** is shorter deferred work: promise reactions, `queueMicrotask()`, and `MutationObserver`. After the stack is empty, the host drains every microtask, including microtasks queued by other microtasks, before the next task.

**Question: In what order do synchronous code, promises, and timers run?**
Synchronous code runs first. Then the microtask queue. Then the next task, such as a `setTimeout` callback. This snippet logs `1`, `4`, `3`, `2`:

```javascript
console.log(1);
setTimeout(() => console.log(2), 0);
Promise.resolve().then(() => console.log(3));
console.log(4);
```

```mermaid
sequenceDiagram
  participant Stack as Call stack
  participant Micro as Microtasks
  participant Task as Tasks
  Stack->>Stack: console.log(1)
  Stack->>Task: schedule setTimeout
  Stack->>Micro: schedule Promise.then
  Stack->>Stack: console.log(4)
  Stack->>Micro: run then, log 3
  Micro->>Task: next task
  Task->>Stack: log 2
```

**Question: Why do promise callbacks run before `setTimeout(..., 0)`?**
A promise reaction is a microtask. A timer callback is a task. The host finishes the current task, then runs all microtasks, and only then starts the timer task. `setTimeout(fn, 0)` means "as soon as the host can run another task," after a minimum delay that browsers often clamp.

**Question: What is `queueMicrotask()` for?**
`queueMicrotask(fn)` schedules `fn` on the microtask queue without creating a promise. Use it when a cache hit and a cache miss must both notify listeners asynchronously, so the caller always sees the same order. Prefer it over `Promise.resolve().then(fn)` when you only need a microtask: a throw from `fn` is reported as a normal exception, not as a rejected promise.

**Question: What is microtask starvation?**
Microtask starvation happens when microtasks keep enqueueing more microtasks. The host drains that queue until it is empty, so timers, I/O, and rendering wait. A recursive `queueMicrotask` or an endless promise chain can freeze the page. Bound the work, or yield with a task such as `setTimeout` or `scheduler.yield()` when the host provides it.

**Question: Where does `requestAnimationFrame` sit relative to tasks and microtasks?**
`requestAnimationFrame` runs before the next paint, after the current task and its microtasks. Use it for visual updates. Use a microtask for work that must finish before the next task. Use a task or idle callback for work that can wait until after paint.

**Question: How does a long synchronous function affect the page?**
A long function occupies the call stack. Clicks, timers, promise reactions, and rendering all wait until that function returns. Split CPU work, move it to a **Web Worker**, or yield between chunks so the event loop can run other tasks.

### Node.js event loop

**Question: How does the Node.js event loop differ from the browser loop?**
Node uses libuv phases. Each phase has a FIFO callback queue. The phases that matter in interviews are **timers** (`setTimeout`, `setInterval`), **pending callbacks**, **poll** (I/O), **check** (`setImmediate`), and **close callbacks**. Between phases, Node drains the next-tick queue and the microtask queue.

```mermaid
flowchart TD
  Timers[timers: setTimeout and setInterval] --> Pending[pending callbacks]
  Pending --> Poll[poll: I/O]
  Poll --> Check[check: setImmediate]
  Check --> Close[close callbacks]
  Close --> Timers
```

**Question: What is the difference between `process.nextTick()`, `queueMicrotask()`, `setImmediate()`, and `setTimeout()`?**
`process.nextTick()` uses Node's next-tick queue, which runs after the current operation and before the event loop continues. `queueMicrotask()` uses the promise microtask queue. `setImmediate()` runs in the check phase. `setTimeout(fn, 0)` runs in the timers phase after a minimum delay.

In a CommonJS module, next-tick callbacks run before promise microtasks. In an ES module, Node is already draining microtasks while the module evaluates, so a `queueMicrotask` scheduled there can run before `process.nextTick`. For portable deferral, prefer `queueMicrotask()`. Recursive `process.nextTick()` can starve I/O.

**Question: When does `setImmediate()` run before `setTimeout(..., 0)` in Node?**
Inside an I/O callback, `setImmediate()` runs in the following check phase, before timers. From the main module, the order is not guaranteed: it depends on process startup timing. Do not write production logic that depends on that race.

**Question: What does "non-blocking I/O" mean in Node?**
Node starts the I/O, returns to the event loop, and later runs your callback when the kernel reports completion. The JavaScript thread stays free for other requests. A CPU-heavy loop or a synchronous `fs.readFileSync` still blocks that thread. Move CPU work to a worker thread or another process.

---

## Part 2 — Promises and async/await

### Promise model

**Question: What is a Promise?**
A **Promise** is an object that represents the eventual result of an asynchronous operation. It starts **pending**. It then **fulfills** with a value or **rejects** with a reason. Once settled, the state does not change. Handlers attached with `then`, `catch`, or `finally` run as microtasks, even if the promise is already settled.

```mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Fulfilled: resolve(value)
  Pending --> Rejected: reject(reason)
  Fulfilled --> [*]
  Rejected --> [*]
```

**Question: What is the difference between resolved and fulfilled?**
**Fulfilled** means the promise has a success value. **Resolved** means the promise is locked to follow another promise or thenable. A promise can be resolved and still pending, if it is waiting on the inner promise. In everyday speech people say "resolved" when they mean "fulfilled." In an interview, name the distinction.

**Question: How does promise chaining work?**
`then` returns a new promise. If the handler returns a value, the next promise fulfills with that value. If it returns a promise, the next promise follows that promise. If it throws, the next promise rejects. A missing rejection handler lets the rejection travel down the chain until a `catch` or a second argument to `then`.

```javascript
fetch("/api/user")
  .then((res) => res.json())
  .then((user) => user.name)
  .catch((err) => console.error(err));
```

**Question: What does the Promise executor run, and when?**
`new Promise(executor)` calls `executor` immediately and synchronously. `resolve` and `reject` settle the promise. A throw inside the executor rejects the promise. Do not start work after you already returned from the executor unless that work is truly asynchronous.

**Question: What is `Promise.withResolvers()`?**
`Promise.withResolvers()` returns `{ promise, resolve, reject }` in the same scope. Use it when an event, a stream, or a queue must settle a promise later, without wrapping that logic inside the executor.

```javascript
const { promise, resolve, reject } = Promise.withResolvers();
socket.once("data", resolve);
socket.once("error", reject);
```

**Question: What is `Promise.try()`?**
`Promise.try(fn, ...args)` calls `fn` synchronously and wraps the result in a promise. A synchronous throw becomes a rejection. A returned promise is adopted. Use it to lift a callback that may be sync or async into one chain. `Promise.resolve().then(fn)` always calls `fn` later, as a microtask.

### Combinators

**Question: When do you use `Promise.all`, `allSettled`, `race`, and `any`?**
Use **`Promise.all`** when every result is required. It fulfills with an array in input order, and rejects as soon as one input rejects. Use **`Promise.allSettled`** when you need every outcome, success or failure. Use **`Promise.race`** for the first settlement, success or failure. Use **`Promise.any`** for the first fulfillment; if every input rejects, it rejects with an `AggregateError`.

| Method | Fulfills when | Rejects when | Result |
| --- | --- | --- | --- |
| `all` | every input fulfills | one input rejects | array of values |
| `allSettled` | every input settles | never because of an input rejection | array of `{ status, value }` or `{ status, reason }` |
| `race` | the first settlement is a fulfillment | the first settlement is a rejection | that first value or reason |
| `any` | one input fulfills | every input rejects | first value, or `AggregateError` |

**Question: Does `Promise.all` cancel the other work when one promise rejects?**
No. `Promise.all` rejects the combined promise. The other operations keep running. Their later rejections are marked handled by the combinator, so they do not become unhandled rejections, and their results are ignored. Cancel the rest yourself with `AbortController` when the work is expensive.

**Question: Why is `Promise.race` a weak timeout by itself?**
`Promise.race([fetch(url), timeoutPromise])` rejects when the timer wins, and the fetch keeps running. Prefer `AbortSignal.timeout(ms)` or `AbortController` so the request actually stops. Clear the timer when the fetch wins if you built the timeout by hand.

### async/await

**Question: What does `async`/`await` do to a function?**
An `async` function always returns a promise. `await` pauses that function until the awaited value settles, then resumes it as a microtask. The rest of the program keeps running. `await` on a non-promise wraps that value in `Promise.resolve`.

**Question: How do you run independent async work in parallel with `await`?**
Start the promises first, then await them together. Awaiting one after another serializes the work.

```javascript
const userPromise = fetchUser(id);
const postsPromise = fetchPosts(id);
const [user, posts] = await Promise.all([userPromise, postsPromise]);
```

**Question: What is top-level `await`?**
In a module, `await` can sit at the top level. The module stays in the evaluating state until that promise settles. Importers wait for it. A CommonJS `require()` of that module fails with `ERR_REQUIRE_ASYNC_MODULE` in Node, because `require` is synchronous.

**Question: How do you consume an async iterable?**
Use `for await...of`. Each iteration awaits the next value. Use it for streams, paginated APIs, and async generators.

```javascript
async function* pages(url) {
  let next = url;
  while (next) {
    const res = await fetch(next);
    const body = await res.json();
    yield body.items;
    next = body.next;
  }
}

for await (const items of pages("/api/items")) {
  render(items);
}
```

---

## Part 3 — Async error handling

### Catching failures

**Question: How do you handle errors with `async`/`await`?**
Wrap the awaited calls in `try`/`catch`. A rejected promise throws at the `await`. An `async` function that throws rejects its returned promise. The caller still needs a `catch`, or the rejection is unhandled.

```javascript
async function loadUser(id) {
  try {
    const res = await fetch(`/api/users/${id}`);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return await res.json();
  } catch (err) {
    throw new Error(`Failed to load user ${id}`, { cause: err });
  }
}
```

**Question: Why does `fetch` need an `ok` check?**
`fetch` rejects on a network failure. An HTTP 404 or 500 still fulfills, with `response.ok` set to `false`. Check `res.ok` or `res.status` before you treat the body as success.

**Question: What happens to an unhandled promise rejection?**
If a rejected promise has no rejection handler by the time the microtask queue drains, the host reports an unhandled rejection. In the browser that is the `unhandledrejection` event. In Node it can terminate the process, depending on version and flags. Attach `.catch()` or `try`/`catch` around `await` at the boundary that can recover or log.

**Question: How do `then(success, failure)` and `.catch()` differ?**
`.catch(fn)` is `then(undefined, fn)`. A failure handler passed as the second argument to `then` does not catch a throw from the success handler on the same `then`. A later `.catch()` does catch that throw.

```javascript
promise.then(
  () => {
    throw new Error("boom");
  },
  () => {
    // does not run for the throw above
  },
).catch((err) => {
  // runs
});
```

**Question: What does `finally` do on a promise?**
`finally(fn)` runs after fulfillment or rejection, then passes the original settlement through, unless `fn` throws or returns a rejected promise. Use it for cleanup. Do not return a value from `finally` expecting it to replace the result; the return value is ignored unless it is a thenable that rejects.

**Question: How should you rethrow an error with more context?**
Throw a new `Error` and pass the original as `cause`. Logs and debuggers can walk `error.cause`. Keep the original stack by preserving the cause object.

**Question: When do you use `AggregateError` and `SuppressedError`?**
`AggregateError` holds several independent failures from one operation, as `Promise.any` does when every input rejects. `SuppressedError` holds a primary error plus an error that happened during cleanup. `error.cause` wraps one failure with extra context.

**Question: How do you cancel async work?**
Create an `AbortController`, pass `controller.signal` to `fetch` or to your own API, and call `controller.abort()` when the caller no longer needs the result. `AbortSignal.timeout(ms)` aborts with a `TimeoutError`. `AbortSignal.any([userSignal, timeoutSignal])` aborts when either signal aborts. Check `signal.aborted` in long loops, and listen for the `abort` event when you own the work.

```mermaid
flowchart LR
  Caller[Caller] --> Controller[AbortController]
  Controller --> Signal[signal]
  Signal --> Fetch[fetch]
  Signal --> Loop[long loop]
  Timeout[AbortSignal.timeout] --> Any[AbortSignal.any]
  Signal --> Any
  Any --> Fetch
  Cancel[user cancel or unmount] --> Controller
```

**Question: How do you avoid a race in search-as-you-type?**
Abort the previous request when a new query starts, or ignore a response whose query is no longer current. Debounce the input, then fetch. Without that guard, a slow older response can overwrite a newer one.

```javascript
let controller;

async function search(query) {
  controller?.abort();
  controller = new AbortController();
  const res = await fetch(`/api/search?q=${encodeURIComponent(query)}`, {
    signal: controller.signal,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
```

**Question: How do you limit concurrency?**
Run a pool: keep at most `n` promises in flight, and start the next item when one finishes. `Promise.all` on a thousand fetches can exhaust sockets and memory. A semaphore or a small worker queue keeps throughput without flooding the server.

---

## Part 4 — Closures, scope, and this

### Scope and closures

**Question: What is a closure?**
A **closure** is a function that keeps access to variables from the scope where it was created, even after that outer function has returned. The inner function holds a live binding, not a snapshot of the value at creation time, unless you copy the value into a new binding.

```javascript
function makeCounter() {
  let count = 0;
  return function increment() {
    count += 1;
    return count;
  };
}

const next = makeCounter();
next(); // 1
next(); // 2
```

```mermaid
flowchart TD
  Global[Global scope] --> Outer[makeCounter scope: count]
  Outer --> Inner[increment closure]
  Inner -->|reads and writes| Outer
```

**Question: Why did `var` in a loop log the last index, and how do `let` and a closure fix it?**
`var` is function-scoped, so every callback shares one `i`. After the loop, `i` is the end value. `let` creates a new binding per iteration, so each callback closes over its own `i`. An IIFE that takes `i` as an argument also copies the value.

```javascript
for (var i = 0; i < 3; i += 1) {
  setTimeout(() => console.log(i), 0); // 3, 3, 3
}

for (let j = 0; j < 3; j += 1) {
  setTimeout(() => console.log(j), 0); // 0, 1, 2
}
```

**Question: What is the temporal dead zone?**
`let` and `const` are hoisted to the top of their block, and they stay uninitialized until the declaration runs. Reading them before that line throws `ReferenceError`. That window is the **temporal dead zone**. `var` is hoisted and initialized to `undefined`.

**Question: What is the difference between `var`, `let`, and `const`?**
`var` is function-scoped and can be redeclared. `let` is block-scoped and can be reassigned. `const` is block-scoped and cannot be rebound. A `const` object can still be mutated. Prefer `const`, use `let` when the binding must change, and leave `var` in old code.

**Question: How can a closure cause a memory leak?**
If a long-lived function, timer, or listener closes over a large object or a DOM node, the garbage collector cannot free that object. Remove listeners, clear timers, and drop references when the feature unmounts. A closure that only needs an id should capture the id, not the whole record.

### this

**Question: How is `this` determined in JavaScript?**
`this` depends on how the function is called.

- A plain call `fn()` sets `this` to `undefined` in strict mode, and to the global object in sloppy mode.
- A method call `obj.fn()` sets `this` to `obj`.
- `fn.call(obj)`, `fn.apply(obj)`, and `fn.bind(obj)` set `this` explicitly.
- `new Fn()` sets `this` to the new instance.
- An arrow function has no own `this`. It uses `this` from the enclosing lexical scope.

**Question: Why do callbacks lose `this`, and how do you keep it?**
Passing `obj.method` as a callback detaches the method from `obj`. Call it as `obj.method()`, wrap it, or bind it. An arrow function defined on the instance also keeps the instance `this`.

```javascript
class Counter {
  count = 0;
  increment = () => {
    this.count += 1;
  };
}
```

**Question: What is the difference between `call`, `apply`, and `bind`?**
`call` invokes the function with a given `this` and a list of arguments. `apply` does the same with an argument array. `bind` returns a new function with `this` fixed, and optional leading arguments. Bound functions ignore later `call` attempts to change `this`.

**Question: How does `this` work in a class method passed to `setTimeout`?**
`setTimeout(this.method, 0)` calls `method` as a plain function, so `this` is lost. Pass `() => this.method()`, or bind the method, or define the method as an arrow class field.

---

## Part 5 — Modules

### ES modules

**Question: What is an ES module?**
An **ES module** is a file with its own scope. It is always in strict mode. `import` and `export` declare the public surface. Top-level `var` in a module does not become a global. Browsers load a module with `<script type="module">`. Node treats a file as ESM when it uses `.mjs`, or `.js` under `"type": "module"`.

**Question: What are live bindings?**
An import is a live binding to the exporter's variable. If the exporting module later assigns a new value, the importer sees the new value. The importer cannot assign to the imported binding. CommonJS `require` copies the exported value at load time, except when the export is an object whose properties later change.

```javascript
// counter.js
export let count = 0;
export function inc() {
  count += 1;
}

// main.js
import { count, inc } from "./counter.js";
inc();
console.log(count); // 1
```

**Question: What are the three steps of loading a module?**
The host **loads** the module and its dependencies, **links** the imports to exports, then **evaluates** the code. Static `import` declarations are resolved before evaluation, which is why bundlers can tree-shake unused exports. A module evaluates once per realm. Later imports reuse the same module namespace.

```mermaid
flowchart LR
  Spec[Module specifier] --> Load[Load and parse]
  Load --> Link[Link live bindings]
  Link --> Eval[Evaluate once]
  Eval --> Cache[Module map cache]
```

**Question: How do circular ES module dependencies work?**
The linker can connect a cycle because imports are live bindings. Evaluation still runs in dependency order. If module A reads an export from module B before B has initialized that export, A sees the temporal dead zone or `undefined`, depending on the binding. Break cycles by moving shared state to a third module, or by reading the value later, inside a function.

**Question: When do you use dynamic `import()`?**
Use `import(specifier)` to load a module on demand, to load a module whose name is computed, or to import from a classic script. It returns a promise for the module namespace. Static `import` is the default: it is analyzable and can be tree-shaken. `import()` never throws synchronously; failures reject the promise.

**Question: What are import attributes?**
Import attributes tell the host how to load a module. The current keyword is `with`. The older `assert` keyword is non-standard. JSON modules need `with { type: "json" }`. Browsers also support `css` and `text`.

```javascript
import data from "./config.json" with { type: "json" };
const mod = await import("./config.json", { with: { type: "json" } });
```

### CommonJS and interop

**Question: How does CommonJS differ from ES modules?**
CommonJS uses `require` and `module.exports`. Loading is synchronous. Exports are copied values. ES modules use `import` and `export`. Loading can be asynchronous. Exports are live bindings. ES modules support static analysis. CommonJS can `require` inside a condition.

**Question: Can Node `require()` an ES module?**
Yes, on current Node, `require()` can load a synchronous ES module: one with no top-level `await`. The return value is the module namespace, with the default export on `.default`. A cycle that crosses the CommonJS and ESM boundary throws `ERR_REQUIRE_CYCLE_MODULE`. Prefer ESM for new Node code, and keep interop at the package boundary.

**Question: What is tree shaking?**
**Tree shaking** is dead-code elimination based on ES module `import` and `export`. The bundler drops exports that no importer uses, when the module has no side effects. Mark `"sideEffects": false` in `package.json` only when that is true. Dynamic `require`, computed property access, and modules that mutate globals block shaking.

**Question: What does `"exports"` in `package.json` do?**
The `exports` field is the public entry map of a package. It can point to different files for `import` and `require`, and it hides deep paths that are not listed. Consumers should import the package name or a documented subpath, not an internal file.

---

## Part 6 — Equality and coercion

### Sameness

**Question: What is the difference between `==`, `===`, and `Object.is()`?**
`===` compares without converting types. `==` converts types first, then compares. `Object.is()` is same-value equality: it treats `NaN` as equal to `NaN`, and it treats `+0` and `-0` as different. Use `===` for ordinary comparisons. Use `Object.is` when you must distinguish signed zeros. Use `Number.isNaN(value)` to test for `NaN`.

| Comparison | `NaN` and `NaN` | `+0` and `-0` | `"0"` and `0` |
| --- | --- | --- | --- |
| `==` | false | true | true |
| `===` | false | true | false |
| `Object.is` | true | false | false |

**Question: What is SameValueZero?**
**SameValueZero** is the equality used by `Map`, `Set`, and `Array.prototype.includes`. It treats `NaN` as equal to `NaN`, and `+0` as equal to `-0`. That is why `set.has(NaN)` works and `[NaN].indexOf(NaN)` returns `-1`: `indexOf` uses `===`.

**Question: Why is `null == undefined` true, and `null === undefined` false?**
Loose equality treats `null` and `undefined` as equal to each other and to nothing else, except the legacy `document.all` quirk. Strict equality requires the same type, so `null === undefined` is false. `value == null` is the one loose check that is still common: it matches both `null` and `undefined`.

**Question: Why do objects compare by identity?**
`===` on objects asks whether both sides are the same reference. `{ a: 1 } === { a: 1 }` is false. Compare fields, or keep one shared instance. JavaScript has no built-in deep equality operator.

**Question: What are truthy and falsy values?**
The falsy values are `false`, `0`, `-0`, `0n`, `""`, `null`, `undefined`, and `NaN`. Every other value is truthy, including `"0"`, `"false"`, `[]`, and `{}`. Use an explicit check when `0` or `""` is a valid value.

**Question: When do you use `??` and `?.`?**
`??` returns the right side only when the left side is `null` or `undefined`. `||` returns the right side for any falsy left side, including `0` and `""`. `?.` short-circuits to `undefined` when the base is `null` or `undefined`. Combine them: `user.profile?.name ?? "Anonymous"`.

**Question: How does `typeof` behave, and when is `instanceof` better?**
`typeof null` is `"object"`, a historical bug. `typeof` is reliable for primitives and for `"function"`. `instanceof` walks the prototype chain, so it fails across realms such as an iframe. For arrays use `Array.isArray`. For a plain object check, combine `typeof value === "object"` with a null check, or use a schema.

**Question: What does `Object.hasOwn()` do?**
`Object.hasOwn(obj, key)` is true when `obj` has that own property. It replaces `obj.hasOwnProperty(key)`, and it works on objects with a null prototype. The `in` operator also returns true for inherited properties.

---

## Part 7 — Debounce, throttle, and rate control

### Timing patterns

**Question: What is debounce?**
**Debounce** delays a function until calls have stopped for `wait` milliseconds. Each new call resets the timer. Use it for search boxes, resize handlers that should run after the user finishes, and autosave after typing pauses.

```javascript
function debounce(fn, wait) {
  let timer;
  return function debounced(...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), wait);
  };
}
```

```mermaid
sequenceDiagram
  participant User as Calls
  participant Debounce as Debounce
  participant Fn as Function
  User->>Debounce: call
  User->>Debounce: call
  User->>Debounce: call
  Note over Debounce: wait after last call
  Debounce->>Fn: run once
```

**Question: What is throttle?**
**Throttle** runs a function at most once per `wait` milliseconds. Extra calls during that window are dropped or saved for a trailing run. Use it for scroll, pointer move, and analytics pings that must keep a steady rate.

```javascript
function throttle(fn, wait) {
  let last = 0;
  let timer;
  return function throttled(...args) {
    const now = Date.now();
    const remaining = wait - (now - last);
    if (remaining <= 0) {
      clearTimeout(timer);
      timer = undefined;
      last = now;
      fn.apply(this, args);
    } else if (!timer) {
      timer = setTimeout(() => {
        last = Date.now();
        timer = undefined;
        fn.apply(this, args);
      }, remaining);
    }
  };
}
```

```mermaid
sequenceDiagram
  participant User as Calls
  participant Throttle as Throttle
  participant Fn as Function
  User->>Throttle: call
  Throttle->>Fn: run
  User->>Throttle: call ignored
  User->>Throttle: call ignored
  Note over Throttle: wait elapsed
  User->>Throttle: call
  Throttle->>Fn: run
```

**Question: When do you choose debounce over throttle?**
Debounce waits for quiet. Throttle guarantees a maximum rate during continuous input. A search field usually wants debounce, plus abort of the previous fetch. A scroll listener that updates a sticky header usually wants throttle, often aligned to `requestAnimationFrame`.

**Question: What are leading and trailing calls?**
A **leading** call runs on the first event in a burst. A **trailing** call runs after the burst ends. Debounce is often trailing only, so the last typed value wins. Throttle is often leading, so the UI reacts at once, with an optional trailing call so the last position is not lost.

**Question: How do you cancel a debounced or throttled function?**
Keep the timer id in the closure and expose `cancel()` that clears it. Call `cancel` on unmount so a late timer cannot touch a destroyed view. Also abort any in-flight fetch the delayed function started.

**Question: How does `requestAnimationFrame` relate to throttle?**
For visual work, schedule one `requestAnimationFrame` and ignore further events until that frame runs. The browser then updates at most once per paint. A millisecond throttle can still run more often than the display, or miss a frame.

---

## Part 8 — Prototypes, classes, and objects

### Prototype chain

**Question: What is the prototype chain?**
Every object has an internal prototype link. A property lookup checks the object, then its prototype, then that prototype's prototype, until `null`. Methods on `Array.prototype` are found this way. `Object.getPrototypeOf(obj)` reads the link. `Object.create(proto)` makes an object with a chosen prototype.

```mermaid
flowchart BT
  Instance[dog instance] --> DogProto[Dog.prototype]
  DogProto --> AnimalProto[Animal.prototype]
  AnimalProto --> ObjProto[Object.prototype]
  ObjProto --> Null[null]
```

**Question: How do ES classes relate to prototypes?**
A `class` is syntax over the prototype model. Methods live on `Constructor.prototype`. `extends` sets the subclass prototype to the superclass. `super()` calls the parent constructor. Instances still share methods through the chain.

**Question: What do private fields give you?**
A `#field` is visible only inside the class body. It is not a string property, so it does not show up in `Object.keys` or JSON. Use private fields for invariants the outside should not touch. A TypeScript `private` field is a compile-time check only, unless you emit a real `#` field.

**Question: What does `new` do?**
`new Fn()` creates an object, sets its prototype to `Fn.prototype`, calls `Fn` with `this` bound to that object, and returns the object unless `Fn` returns another object. Arrow functions cannot be constructors.

**Question: When do you prefer composition over inheritance?**
Prefer composition when the relationship is "has a" or "uses a." Deep class trees couple callers to parent internals. A function or a small object that receives dependencies is easier to test and to replace. Use inheritance when the subtype truly is a substitutable kind of the parent, and keep the tree shallow.

**Question: What is a property descriptor?**
A descriptor records `value` or `get`/`set`, plus `writable`, `enumerable`, and `configurable`. `Object.defineProperty` can make a read-only or hidden property. `Object.freeze` makes own properties non-writable and non-configurable. Freeze is shallow: nested objects stay mutable unless you freeze them too.

---

## Part 9 — Collections, copies, and memory

### Maps, sets, and copies

**Question: When do you use `Map` or `Set` instead of an object or array?**
Use `Map` when keys are not strings, when you add and delete keys often, or when you need insertion order with any key type. Use `Set` for unique values. Object keys coerce to strings, and objects inherit keys from `Object.prototype` unless you use `Object.create(null)` or `Map`. `Map` and `Set` compare keys with SameValueZero.

**Question: What are `WeakMap` and `WeakSet` for?**
A **WeakMap** holds object keys weakly. If nothing else references the key, the entry can be collected. Use it to attach private data to an object you do not own, such as DOM nodes. Weak collections are not iterable, because the set of live keys can change during garbage collection.

**Question: What is the difference between a shallow copy and a deep copy?**
A shallow copy duplicates the top level. Nested objects stay shared. Spread, `Object.assign`, and `Array.prototype.slice` are shallow. `structuredClone(value)` deep-copies structured-cloneable data, including cycles, `Map`, `Set`, `Date`, and `ArrayBuffer`. It throws on functions, DOM nodes, and other non-cloneable values. `JSON.parse(JSON.stringify(value))` drops `undefined`, functions, and symbols, turns `Date` into a string, and fails on cycles.

**Question: What common patterns leak memory in JavaScript?**
Uncleared timers and intervals, forgotten event listeners, detached DOM nodes still referenced from JS, unbounded caches, closures over large objects, and growing arrays used as logs. In a SPA, clean up on unmount. Cap caches. Prefer `WeakMap` for metadata keyed by objects with a shorter life.

**Question: How does garbage collection decide what to free?**
The collector frees objects that are unreachable from roots: the global object, the current stack, and active closures. Reachability is what matters. Setting a variable to `null` helps only when that was the last reference. Cycles of objects are collectable if the cycle itself is unreachable.

---

## Part 10 — Advanced techniques

### Functions and data flow

**Question: What is currying?**
**Currying** turns `f(a, b, c)` into `f(a)(b)(c)`. Each call takes one argument and returns a function until all arguments arrive. Use it when you want to fix the first arguments and reuse the rest, such as a logger bound to a request id.

```javascript
const curry = (fn) => {
  const arity = fn.length;
  return function next(...args) {
    if (args.length >= arity) return fn(...args);
    return (...more) => next(...args, ...more);
  };
};
```

**Question: What is partial application?**
**Partial application** fixes some arguments now and returns a function that takes the rest. `bind` is partial application for `this` and leading arguments. Currying is the special case of one argument per call.

**Question: What is function composition?**
**Composition** builds a new function by piping the output of one function into the next. `compose(f, g)(x)` is `f(g(x))`. Small pure functions compose cleanly. Keep side effects at the edges.

**Question: What is memoization?**
**Memoization** caches a function's result for a given input. Use it for expensive pure functions. Choose a cache key that matches equality of the arguments. Cap the cache, or use a `WeakMap` when the key is an object. Do not memoize a function that reads changing external state.

**Question: What is a higher-order function?**
A **higher-order function** takes a function as an argument, returns a function, or both. `map`, `filter`, `debounce`, and `curry` are higher-order. They let you pass behavior without repeating the surrounding control flow.

### Iterators, generators, and modern syntax

**Question: What is the iterator protocol?**
An **iterator** has a `next()` method that returns `{ value, done }`. An **iterable** has `[Symbol.iterator]()` that returns an iterator. `for...of`, spread, and `Array.from` use that protocol. Arrays, strings, `Map`, and `Set` are iterable.

**Question: What is a generator?**
A **generator** is a function declared with `function*` that returns an iterator. `yield` pauses the function and produces a value. The caller resumes it with `next()`. Generators are lazy: they compute the next value on demand, which fits large or infinite sequences.

```javascript
function* ids() {
  let n = 1;
  while (true) {
    yield n;
    n += 1;
  }
}
```

**Question: What are iterator helpers?**
Iterator helpers are lazy methods on iterators: `map`, `filter`, `take`, `drop`, `flatMap`, `reduce`, and `toArray`. They process values without building an intermediate array. `map` and `filter` return another iterator. `take(n)` is how you stop an infinite generator.

```javascript
const firstEvenSquares = [1, 2, 3, 4, 5, 6]
  .values()
  .filter((n) => n % 2 === 0)
  .map((n) => n * n)
  .take(2)
  .toArray(); // [4, 16]
```

**Question: What does `using` do?**
`using resource = open()` declares a block-scoped resource. When the block exits, the runtime calls `resource[Symbol.dispose]()`. `await using` calls `[Symbol.asyncDispose]()`. The value must be `null`, `undefined`, or an object with the matching dispose method. This replaces many `try`/`finally` cleanup blocks. `using` is Baseline 2026; confirm the runtime before you rely on it in production.

**Question: What is `Proxy` used for?**
A **Proxy** wraps an object and intercepts operations such as get, set, and `has`. Use it for validation, logging, or a virtual API. Keep traps cheap. A proxy is not a security boundary: code that holds the target can still bypass the proxy. Pair traps with `Reflect` so default behavior stays correct.

**Question: What are symbols for?**
A **symbol** is a unique primitive key. `Symbol("id")` never equals another symbol. Use symbols for protocol hooks such as `Symbol.iterator`, or for properties that should not collide with string keys. `Symbol.for("id")` returns a shared symbol from the global registry.

### Dates, JSON, and resources

**Question: Why is `Date` hard to use, and what is `Temporal`?**
`Date` mixes a timestamp with local or UTC components, mutates in place, and has unreliable string parsing. **`Temporal`** splits those jobs into types such as `Temporal.Instant`, `Temporal.PlainDate`, `Temporal.ZonedDateTime`, and `Temporal.Duration`. Temporal is Baseline 2026 and newly available; keep `Date` or a library where the runtime is older.

**Question: What can `JSON.stringify` not represent?**
It omits `undefined`, functions, and symbols in objects. It converts `undefined` in arrays to `null`. It throws on `BigInt` and on cycles. `Date` becomes an ISO string. Use a replacer, a reviver, or a dedicated serializer when those values matter.

---

## Part 11 — Browser events, workers, and security

### Events

**Question: What is the difference between capturing and bubbling?**
An event travels down from `window` to the target in the **capture** phase, then back up in the **bubble** phase. `addEventListener(type, fn)` listens on the bubble phase by default. Pass `{ capture: true }` to listen on the way down. `event.stopPropagation()` stops further travel. `event.preventDefault()` cancels the default action, such as following a link.

```mermaid
flowchart TD
  Window[window capture] --> Document[document capture]
  Document --> Parent[parent capture]
  Parent --> Target[target]
  Target --> ParentBubble[parent bubble]
  ParentBubble --> DocumentBubble[document bubble]
  DocumentBubble --> WindowBubble[window bubble]
```

**Question: What is event delegation?**
**Event delegation** puts one listener on a parent and uses `event.target` to see which child fired. It works for lists that grow and shrink, and it uses less memory than a listener per row. Check `event.target.closest(selector)` so a click on a nested icon still matches the row.

**Question: What is the difference between `event.target` and `event.currentTarget`?**
`target` is the node that received the event. `currentTarget` is the node whose listener is running. In a delegated handler, `currentTarget` is the parent, and `target` is the child that was clicked.

### Workers and security

**Question: When do you use a Web Worker?**
Use a worker for CPU work that would block the main thread: parsing, compression, image processing, or a large sort. Workers have no DOM. They talk to the page with `postMessage`. Transfer an `ArrayBuffer` when you want to move memory instead of copying it.

**Question: What is prototype pollution?**
**Prototype pollution** happens when code writes attacker-controlled keys onto `Object.prototype`, often through a recursive merge of JSON such as `__proto__` or `constructor.prototype`. Later objects inherit unexpected properties. Reject dangerous keys, use `Map` or `Object.create(null)` for dictionaries, and freeze prototypes in high-risk services.

**Question: How does XSS relate to JavaScript in the browser?**
Cross-site scripting runs attacker script in your origin. That script can read tokens, call APIs as the user, and change the page. Set `textContent` for untrusted text. Avoid `innerHTML` with untrusted strings. Use a Content Security Policy. Treat any HTML you insert as a security decision.

**Question: What is the same-origin policy, in one sentence a senior should say?**
A page can freely read data from its own origin: scheme, host, and port. Cross-origin reads need CORS headers from the server. CORS is a browser read restriction. The server still has to check the session or token.

---

## Part 12 — Output puzzles

Walk these out loud. Name the queue or the binding that decides the order.

**Question: What does this snippet log?**
This snippet logs `A`, `E`, `C`, `D`, `B`.

```javascript
console.log("A");
setTimeout(() => console.log("B"), 0);
Promise.resolve().then(() => console.log("C"));
queueMicrotask(() => console.log("D"));
console.log("E");
```

Synchronous logs first. Promise reactions and `queueMicrotask` share the microtask queue, in schedule order. The timer runs as a later task.

**Question: What does this async snippet log?**
This snippet logs `3`, `1`, `4`, `2`.

```javascript
async function run() {
  console.log("1");
  await null;
  console.log("2");
}
console.log("3");
run();
console.log("4");
```

`run()` starts synchronously until the first `await`. The continuation after `await` is a microtask, so `4` logs before `2`.

**Question: What does this `this` snippet log?**
This snippet logs `Ada`, then `undefined` in strict mode or in a module.

```javascript
const obj = {
  name: "Ada",
  greet() {
    console.log(this.name);
  },
};
const greet = obj.greet;
obj.greet();
greet();
```

The second call is a plain function call, so `this` is unbound from `obj`.

**Question: What does this object rebinding snippet log?**
This snippet logs `2`.

```javascript
let a = { n: 1 };
let b = a;
a.n = 2;
a = { n: 3 };
console.log(b.n);
```

`b` still points at the original object. Rebinding `a` leaves `b` unchanged.

**Question: What does this loose-equality snippet log?**
This snippet logs `true`, `false`, `true`.

```javascript
console.log([] == false);
console.log([] === false);
console.log([0] == false);
```

Loose equality converts the array with `ToPrimitive`, so `[]` becomes `""`, then `0`, and `false` becomes `0`. Strict equality sees different types. Prefer `===` and explicit checks.

**Question: What does this live-binding import print?**
This pair prints `1`, then `2`.

```javascript
// dep.js
export let value = 1;
setTimeout(() => {
  value = 2;
}, 0);

// main.js
import { value } from "./dep.js";
console.log(value);
setTimeout(() => console.log(value), 0);
```

The import is a live binding. After the timer in `dep.js` assigns `2`, `main.js` reads the updated value.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Event loop | Host loop that runs one task, then drains microtasks, then may render |
| Task | Queued work such as a timer, an event, or a script start |
| Microtask | Deferred work from promises, `queueMicrotask`, or `MutationObserver` |
| Call stack | The functions running now on the single JavaScript thread |
| Promise | Object for a future fulfillment value or rejection reason |
| Fulfilled | Promise state after a successful result |
| Rejected | Promise state after a failure reason |
| `async` function | Function that always returns a promise |
| `await` | Pause an async function until a value settles, then resume as a microtask |
| `AbortController` | Object whose signal cancels `fetch` and other abortable work |
| Closure | Function that keeps access to bindings from its creating scope |
| Temporal dead zone | Window where a `let` or `const` binding exists and cannot be read |
| Live binding | ES module import that tracks the exporter's current value |
| Tree shaking | Bundler drop of unused ES module exports |
| Debounce | Run after calls have stopped for a wait period |
| Throttle | Run at most once per wait period |
| SameValueZero | Equality used by `Map`, `Set`, and `includes`, with `NaN` equal to `NaN` |
| Prototype chain | Lookup path from an object through its prototypes to `null` |
| `structuredClone` | Deep copy for structured-cloneable values, including cycles |
| Event delegation | One parent listener that handles events from current and future children |
| Web Worker | Background thread for CPU work, with no DOM access |

---

## Formulas

- **Microtask before timer:** sync code → microtasks → next task
- **Promise chain:** handler return value fulfills the next promise; throw or rejected return rejects it
- **Parallel await:** start promises, then `await Promise.all([...])`
- **Debounce:** reset the timer on every call; run after `wait` ms of quiet
- **Throttle:** run, then ignore or trail calls until `wait` ms have passed
- **Strict equality default:** use `===`; use `== null` only to match `null` and `undefined`
- **Nullish default:** `value ?? fallback` keeps `0` and `""`
- **Own property:** `Object.hasOwn(obj, key)`
- **Cancel fetch:** `fetch(url, { signal: controller.signal })`
- **JSON module:** `import data from "./file.json" with { type: "json" }`

---

*Study aid. Answers match current MDN, ECMAScript, HTML, and Node.js documentation.*
