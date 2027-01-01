# DDD, TDD, and SDD — Reference

Study notes on Domain-Driven Design, Test-Driven Development, and Spec-Driven Development. In this file, **SDD** means Spec-Driven Development. Definitions and practices below are taken from the sources listed at the end.

**Domain model and bounded context → failing test, then code, then refactor → specification, plan, tasks, implementation, validation.**

---

## 1. Domain-Driven Design (DDD)

### What it is

**Domain-Driven Design** is an approach to complex software that (1) focuses on the **core domain**, (2) explores models with domain practitioners and software practitioners together, and (3) speaks a **ubiquitous language** inside an explicitly **bounded context** [1][2].

A **domain** is the subject area the software serves. A **model** is a set of abstractions that describes selected aspects of that domain and is used to solve problems in it [1].

DDD has two layers of work [3][4]:

- **Strategic design:** split a large domain into bounded contexts and map how they relate.
- **Tactical design:** build the model inside one context with entities, value objects, aggregates, services, repositories, and domain events.

### Strategic design

**Ubiquitous language** is a language built around the domain model and used by every team member in a bounded context, in speech, writing, diagrams, and code. A change in the language is a change to the model [1].

**Bounded context** is the boundary, often a subsystem or one team's work, inside which one model is defined and applicable. Large systems keep several models. Each context stays internally consistent. Shared words such as Customer or Product can mean different things in different contexts [1][5].

A **context map** records the relationships between contexts. Common relationships include Customer/Supplier, Open Host Service with a Published Language, Anticorruption Layer, and Separate Ways [1][4].

An **anticorruption layer** is a translation layer. The downstream system talks to an upstream system through that system's existing interface, and internally converts between the two models so the upstream model does not leak in [1].

**Core domain** is the part of the model that is the real business asset. Keep it small, put the strongest modeling effort there, and justify other work by how it supports that core [1]. Microsoft's drone-delivery write-up uses the same split: shipping and drone management are core; invoicing is supporting; user accounts can be generic [4].

### Tactical design

| Pattern | Meaning | Example |
| --- | --- | --- |
| Entity | Object defined by identity that continues through time, even if attributes change | Customer, Account, Delivery [1][3] |
| Value object | Object defined only by its attributes; immutable; no identity | Money, Address, Location, PackageWeight [1][3] |
| Aggregate | Cluster of domain objects treated as one unit, with one root | Order plus its line items [1][6] |
| Domain service | Stateless operation that is not a natural responsibility of one entity or value object | Scheduler that assigns a drone [1][3] |
| Repository | Collection-like access to aggregates, hiding storage details | `orders.findById(orderId)` [1][7] |
| Domain event | Something that happened in the domain that experts care about | DeliveryCompleted, Delivery cancelled [1][3] |

Aggregate rules that change design [1][3][6]:

- External objects hold references only to the aggregate root.
- Load and save whole aggregates.
- Keep a transaction inside one aggregate.
- Reference other aggregates by identity, for example `DroneId`, not by embedding the other aggregate.
- Across aggregates, use eventual consistency, often through domain events.

### Example: shipping context

Microsoft's drone-delivery example models a shipping bounded context like this [3][4]:

- Aggregates: `Delivery`, `Package`, `Drone`, `Account`.
- Child entities of `Delivery`: `Confirmation`, `Notification`.
- Child entities of `Package`: `Tag`.
- Value objects: `Location`, `ETA`, `PackageWeight`, `PackageSize`.
- Domain events: `DeliveryCreated`, `DeliveryCompleted`, `DroneStatus`.
- Domain services: `Scheduler` to plan a delivery, `Supervisor` to watch for failure or timeout.

`Delivery` stores `DroneId` and `PackageId`. A delivery can be created or cancelled without locking the drone or account aggregates. `Delivery` itself holds the rule for whether cancellation is still allowed, for example until a drone picks up the package [3].

### Minimal model sketch

```javascript
class Money {
  constructor(amount, currency) {
    this.amount = amount;
    this.currency = currency;
    Object.freeze(this);
  }

  add(other) {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
    return new Money(this.amount + other.amount, this.currency);
  }
}

class Order {
  constructor(id) {
    this.id = id;
    this.lines = [];
    this.status = "open";
  }

  addLine(sku, quantity, price) {
    if (this.status !== "open") {
      throw new Error("Cannot change a closed order");
    }
    this.lines.push({ sku, quantity, price });
  }

  close() {
    this.status = "closed";
  }
}
```

`Order` is an entity and an aggregate root. `Money` is a value object: two `Money` values with the same amount and currency are interchangeable, and `add` returns a new value.

---

## 2. Test-Driven Development (TDD)

### What it is

**Test-Driven Development** drives design and code with automated tests. Kent Beck's two rules are: write new code only when a failing automated test requires it, and eliminate duplication [8]. Martin Fowler describes TDD as a technique developed by Beck in the late 1990s as part of Extreme Programming [9].

The goal of a TDD cycle is a new system state where previous behavior still works, the new behavior works, the system is ready for the next change, and the programmer can trust those three points [10].

### Canon cycle

Beck's canonical workflow [10]:

1. Write a list of test scenarios for the behavior change.
2. Turn exactly one item into a concrete, runnable test.
3. Change the code so that test, and all previous tests, pass. Add newly discovered cases to the list.
4. Optionally refactor the implementation.
5. Repeat from step 2 until the list is empty.

Fowler summarizes the heart of the loop as **Red → Green → Refactor** [9]:

- **Red:** write a test for the next bit of functionality. It fails.
- **Green:** write the functional code until the test passes.
- **Refactor:** change internal structure without changing observable behavior [11].

Beck's book states the same rhythm: write a little test that does not work, make it work quickly, then remove duplication created while getting it to work [8].

### What the test is for

Writing the test first does two jobs [9]:

- It produces self-testing code, because production code is written to make a test pass.
- It forces an interface decision before the implementation.

The test list is behavioral analysis. Implementation design waits until the refactor step [10]. Convert one list item into a test at a time. Writing every test first, then implementing, creates rework when the first passing test changes an earlier design choice [10].

### Example: cart total

Test list:

- empty cart totals `0`
- one item totals that item's price
- two items total the sum of the prices

First cycle, red:

```javascript
import { describe, expect, test } from "vitest";
import { cartTotal } from "./cart.js";

test("empty cart totals 0", () => {
  expect(cartTotal([])).toBe(0);
});
```

Green:

```javascript
export function cartTotal(items) {
  return 0;
}
```

Next red test:

```javascript
test("two items total the sum of the prices", () => {
  expect(cartTotal([{ price: 10 }, { price: 5 }])).toBe(15);
});
```

Green, then refactor if the implementation collected duplication:

```javascript
export function cartTotal(items) {
  return items.reduce((sum, item) => sum + item.price, 0);
}
```

The expected values `0` and `15` come from the scenario, not from copying the function's output. Beck lists copying computed values into the assertion as a mistake, because it removes the double-check [10].

### Refactoring

**Refactoring** is a change to internal structure that makes software easier to understand and cheaper to modify, without changing observable behavior [11]. In TDD, tests stay green during that step. If a test goes red, behavior changed or the change is wrong [9][11].

---

## 3. Spec-Driven Development (SDD)

### What it is

**Spec-Driven Development** starts with a specification: a contract for how the software should behave, used as the source of truth for generating, testing, and validating code [12][13]. GitHub's Spec Kit describes the shift this way: specifications define the *what* before the *how*, and the work is refined in steps rather than produced from one prompt [14].

IBM defines SDD as a methodology in which a detailed specification is written and agreed before development begins, and that specification is the single source of truth for what to build and how to build it [15].

A vague prompt such as "add photo sharing" leaves the coding agent to guess format, permissions, size limits, and storage. A specification states those decisions, for example JPEG or PNG up to 10 MB, stored under a user-prefixed key, deletable only by the uploader [16].

### Specification spectrum

Piskala and IBM describe three levels of rigor [15][16]:

| Level | What stays true | Typical use |
| --- | --- | --- |
| Spec-first | Spec is written before code. After implementation, the spec may drift. | First feature, prototype, AI prompt that needs initial clarity |
| Spec-anchored | Spec and code stay aligned. Behavior changes update both. Tests catch drift. | Most production systems |
| Spec-as-source | Humans edit the spec. Code is generated and is not hand-edited. | Domains with trusted generation, such as OpenAPI stubs or model-generated embedded code |

IBM's practical advice for spec-anchored work: describe what the system must do in clear, testable terms; include inputs, outputs, data, edge cases, and success criteria; keep the spec light enough to evolve. If refining the spec costs more than fixing a misunderstanding in code, stop polishing and build [15].

### Workflow

A common SDD loop is Specify → Plan → Implement → Validate [16]. GitHub Spec Kit's current core flow is Specify → Plan → Tasks → Implement → Converge, with a project constitution created once [17][18].

| Phase | Question it answers | Output |
| --- | --- | --- |
| Specify | What should the software do, and why? | Behavior, user journeys, acceptance criteria. Tech stack stays out of this step. |
| Plan | How will it be built? | Stack, architecture, data, constraints |
| Tasks | What reviewable pieces of work exist? | Ordered task list |
| Implement | Does the code realize the tasks? | Working change |
| Validate / Converge | Does the result match the spec, plan, and tasks? | Pass, or remaining work |

GitHub's Spec Kit quickstart uses this shorter path for a small feature, after the constitution [18]:

```text
/speckit-constitution Create principles focused on code quality, testing, and maintainability.
/speckit-specify Build a photo organizer with albums grouped by date and a tile preview of each album.
/speckit-plan Use Vite with vanilla JavaScript. Keep images local and store metadata in SQLite.
/speckit-tasks
/speckit-implement
/speckit-converge
```

Repeat implement and converge until convergence reports `Converged` [17]. Production features can add `/speckit-clarify`, `/speckit-checklist`, and `/speckit-analyze` as quality gates [18]. Command spelling depends on the agent; Copilot skills mode uses `/speckit-*` [18].

### Example: login specification

IBM's login example is a usable spec shape [15]:

```text
FEATURE: User Login

OVERVIEW:
Allow registered users to authenticate securely using their email
address and password.

ACCEPTANCE CRITERIA:
1. The login form must accept an email address and password
2. If credentials are valid, redirect the user to the dashboard
3. If credentials are invalid, display a generic error message
   without specifying which field is incorrect
4. Lock the account for 15 minutes after 5 consecutive failed
   login attempts
5. Transmit passwords over HTTPS only — never store in plain text

OUT OF SCOPE:
- Social login (OAuth)
- Two-factor authentication
- Password reset flow

EDGE CASES:
- Catch empty fields client-side before submission
- Redirect expired sessions to the login page with an informational message
- The form must remain functional if JavaScript is disabled
```

That file can live in the repo, for example `/docs/auth-login.md`, and the coding agent can be told to implement the feature described there [15].

---

## 4. How the three fit together

They operate at different layers:

- **DDD** decides the model, the language, and the boundaries.
- **SDD** writes the intended behavior, constraints, and acceptance criteria before implementation.
- **TDD** turns one acceptance case into a failing test, then code, then a refactor.

A practical sequence for one feature:

1. Name the bounded context and the ubiquitous-language terms.
2. Write the spec: behavior, edge cases, out of scope.
3. Plan the technical constraints.
4. For each acceptance case, run a TDD cycle against the public behavior of the aggregate or use case.
5. Validate the result against the spec. If the spec was wrong, change the spec. If the code missed a valid spec, change the code [16].

IBM notes that TDD asks for expected outcomes as tests, while SDD first asks whether the team has clearly defined what is being built and for whom [15].

---

## 5. Q&A

**Question: What is Domain-Driven Design?**
Domain-Driven Design is an approach to complex software that focuses on the core domain, builds the model with domain experts and developers together, and uses a ubiquitous language inside a bounded context [1][2].

**Question: What is a bounded context?**
A bounded context is the boundary inside which one domain model is defined and applicable. Inside that boundary, terms stay consistent. Outside it, the same word can mean something else [1][5].

**Question: How does an entity differ from a value object?**
An entity is defined by identity that continues through time, even when attributes change. A value object is defined only by its attributes, has no identity, and is treated as immutable [1][3].

**Question: What is an aggregate?**
An aggregate is a cluster of domain objects treated as one unit. One entity is the root. Outside references go to the root, and a transaction stays inside one aggregate [1][6].

**Question: When should a concept be a domain service?**
Use a domain service when a domain process is not a natural responsibility of one entity or value object. Scheduling a delivery from drone availability, delivery windows, and routes is one example [1][3].

**Question: What is an anticorruption layer?**
An anticorruption layer is a translation layer that lets a downstream model use an upstream system through that system's existing interface, while converting between the two models [1].

**Question: What is Test-Driven Development?**
Test-Driven Development is a programming workflow that writes a failing automated test first, then writes only the code needed to pass it, then refactors while tests stay green [8][9][10].

**Question: What does Red → Green → Refactor mean?**
Red means write a test that fails. Green means change the code until that test and the previous tests pass. Refactor means improve internal structure without changing observable behavior [8][9][11].

**Question: Should every test be written before any code?**
No. Canon TDD writes a scenario list first, then turns exactly one item into a runnable test, makes it pass, and only then takes the next item [10].

**Question: What is the most common TDD failure?**
Skipping refactor. The tests may still pass, but the code becomes a pile of fragments. Refactoring is part of the cycle [9].

**Question: What is Spec-Driven Development?**
Spec-Driven Development writes a specification of intended behavior first and treats that specification as the source of truth for implementation, tests, and validation [12][13][15].

**Question: How does SDD differ from a one-shot prompt?**
A one-shot prompt leaves unstated requirements for the model to guess. A specification states users, behavior, constraints, edge cases, and success criteria, then the plan and tasks carry that intent into code [12][16].

**Question: What belongs in the specify step, and what belongs in the plan step?**
Specify records what to build and why: users, journeys, acceptance criteria. Plan records how: stack, architecture, data, and constraints [16][18].

**Question: What is the difference between spec-first and spec-anchored development?**
Spec-first writes the spec before coding and may let it drift afterward. Spec-anchored keeps the spec aligned with the code for the life of the system, with tests catching drift [15][16].

**Question: How do DDD, TDD, and SDD work together on one feature?**
DDD names the context and the model. SDD writes the behavior and constraints. TDD implements each acceptance case with a failing test, passing code, and a refactor [1][10][16].

**Question: When is a short prompt enough?**
A short prompt is enough for a small, local change with no hidden constraints. Write a spec when the work is large, long-running, or depends on product or architecture decisions the implementer would otherwise invent [12][15].

**Question: What should you do if validation shows the code and the spec disagree?**
If the spec is wrong or incomplete, update the spec. If the spec is valid and the code missed it, change the code. The spec stays the authority [16].

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| DDD | Design software around a domain model, a shared language, and explicit context boundaries |
| Domain | Subject area the software serves |
| Ubiquitous language | Shared domain language used in speech, docs, and code inside one context |
| Bounded context | Boundary inside which one model applies |
| Core domain | Small, high-value part of the model that deserves the strongest design effort |
| Entity | Domain object defined by identity over time |
| Value object | Domain object defined by attributes, with no identity |
| Aggregate | Consistency boundary with one root entity |
| Domain event | Record of something that happened in the domain |
| Anticorruption layer | Translation layer that protects one model from another |
| TDD | Write a failing test, make it pass, then refactor |
| Red | Failing test for the next behavior |
| Green | Code that makes the current tests pass |
| Refactor | Internal change that preserves observable behavior |
| SDD | Spec-Driven Development: specification first, then plan, tasks, code, and validation |
| Spec-first | Spec written before code; later drift is possible |
| Spec-anchored | Spec kept aligned with code through the life of the system |
| Spec-as-source | Humans edit the spec; code is generated from it |

---

## References

1. Eric Evans, *Domain-Driven Design Reference*, Domain Language, 2015. https://www.domainlanguage.com/ddd/reference/ and https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf
2. DDD Community, *Glossary of Domain-Driven Design Terms*. https://www.dddcommunity.org/resources/ddd_terms/
3. Microsoft Learn, *Use tactical DDD to design microservices*, updated 26 February 2026. https://learn.microsoft.com/en-us/azure/architecture/microservices/model/tactical-domain-driven-design
4. Microsoft Learn, *Use domain analysis to model microservices*, updated 25 February 2026. https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis
5. Martin Fowler, *Bounded Context*, 15 January 2014. https://martinfowler.com/bliki/BoundedContext.html
6. Martin Fowler, *DDD Aggregate*, 23 April 2013. https://martinfowler.com/bliki/DDD_Aggregate.html
7. Martin Fowler, *Repository*. https://www.martinfowler.com/eaaCatalog/repository.html
8. Kent Beck, *Test-Driven Development: By Example*, Addison-Wesley, 2002/2003. Preface rules and Red/Green/Refactor mantra. https://dl.acm.org/citation.cfm?id=579193
9. Martin Fowler, *Test Driven Development*, updated 11 December 2023. https://martinfowler.com/bliki/TestDrivenDevelopment.html
10. Kent Beck, *Canon TDD*, 11 December 2023. https://newsletter.kentbeck.com/p/canon-tdd
11. Martin Fowler, *Definition Of Refactoring* and *Refactoring*. https://martinfowler.com/bliki/DefinitionOfRefactoring.html and https://refactoring.com/
12. GitHub Blog, Den Delimarsky, *Spec-driven development with AI*, 2 September 2025. https://blog.github.com/ai-and-ml/generative-ai/spec-driven-development-with-ai-get-started-with-a-new-open-source-toolkit/
13. GitHub Spec Kit, *Specification-Driven Development (SDD)*. https://github.com/github/spec-kit/blob/main/spec-driven.md
14. GitHub Spec Kit docs, *How to understand Spec-Driven Development*. https://github.github.io/spec-kit/how-to/sdd.html
15. IBM, Anna Gutowska, *What is Spec-Driven Development?*, 19 May 2026. https://www.ibm.com/think/topics/spec-driven-development
16. Deepak Babu Piskala, *Spec-Driven Development: From Code to Contract in the Age of AI Coding Assistants*, arXiv:2602.00180, 30 January 2026. https://arxiv.org/abs/2602.00180
17. GitHub Spec Kit repository README, current SDD flow. https://github.com/github/spec-kit
18. GitHub Spec Kit docs, *Spec-Driven Development Quickstart* and project docs. https://github.github.io/spec-kit/quickstart.html and https://github.github.io/spec-kit/
19. Martin Fowler, *Domain Driven Design*, 22 April 2020. https://martinfowler.com/bliki/DomainDrivenDesign.html

---

*Study aid. Definitions and practices in this file follow the listed sources.*
