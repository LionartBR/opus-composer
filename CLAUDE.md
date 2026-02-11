# CLAUDE.md — ExMA (Explicit Modular Architecture)

This project follows **ExMA v1.0** — an architecture designed to maximize collaboration between human developers and AI assistants.

## Core Principle: Maximum Locality

> If the AI needs external context to understand a piece of code, that code is poorly designed.

Everything the AI needs must be **close and visible**. Every architectural decision should favor code that can be understood without jumping across dozens of files.

---

## The Ten Pillars

### 1. Vertical Slice Architecture
- Organize by **feature/use case**, not by technical layer.
- Preferred structure: `src/features/<feature>/{ mod, command, handler, tests }`.
- If you need to open more than **3-4 files** to understand a feature, refactor.

### 2. Functional Core, Imperative Shell
- **Core** (`src/core/`): pure logic, no side effects, no IO, no async.
- **Shell** (`src/shell/`): IO, persistence, external APIs.
- **Impureim sandwich** pattern: read (impure) → process (pure) → write (impure).
- If a domain function needs `async` or takes a repository as a parameter, it belongs in the shell.

### 3. Deep Modules
- Simple interfaces that hide substantial implementation.
- Avoid: change amplification, cognitive load, unknown unknowns.
- **"Pull complexity downward"** — the AI should use the module without understanding its internals.

### 4. Types as Documentation
- Use rich, specific types instead of generic primitives.
- `ChapterTitle(String)` instead of `String`. `WordCount(u32)` instead of `u32`.
- If you need a comment to explain a parameter, it should be a type.

### 5. Intent-Revealing Structure
- The directory structure should **scream the business domain**.
- Naming: Ports → `ForPlacingOrders`; Events → `OrderPlaced`; Commands → `PlaceOrder`.
- A new developer (or AI) should describe what the system does by looking at the directory structure alone.

### 6. Small and Complete Files
- **200-400 lines** per file. Each file understandable in isolation.
- Signs to split: >400 lines, multiple `impl` blocks, sections with `// --- Helpers ---`.
- The AI should read the entire file and say "I understand what this does" in one sentence.

### 7. Strategic Information Hiding
- Hide design decisions likely to change (Parnas criterion).
- **Law of Demeter**: only talk to your immediate friends.
- If swapping one side of a boundary requires changes on the other, the contract is leaking.

### 8. ADRs and Inline Documentation
- Document architectural decisions **directly in the code** (inline ADRs).
- Document: non-obvious choices, trade-offs, reasons for NOT using an approach.
- If you chose A over B for a specific reason, document it — the AI will suggest B eventually.

### 9. Tests as Specification
- Tests serve as **executable documentation** of requirements.
- Test names describe behavior, readable as natural language sentences.
- Someone should be able to read only the test names and understand what the feature does.

### 10. Explicit Contracts at Boundaries
- Clear interfaces/traits between modules. Never depend on concrete implementations across boundaries.
- **Dependency Rule**: dependencies point toward stability and abstraction.
- **Command-Query Separation**: each method either changes state or returns data, never both.

---

## Domain-Driven Design (DDD)

This project adopts DDD as its strategic design approach. DDD creates **explicit, self-describing domain models** that are ideal for AI comprehension.

### Ubiquitous Language
- All code — types, functions, modules, tests — must use the **language of the business domain**.
- Never use generic technical names (`DataManager`, `ProcessorService`). Use domain terms (`Manuscript`, `PublishChapter`, `MergeScenes`).
- The same term must mean the same thing everywhere: code, tests, docs, and conversations.

### Bounded Contexts
- Identify distinct **bounded contexts** — each with its own model, language, and boundaries.
- Each bounded context maps to a vertical slice or a set of related slices.
- Different contexts may have different meanings for the same word — that's expected and must be made explicit.

### Building Blocks
- **Entities**: objects with identity that persists across state changes (`Manuscript`, `Chapter`).
- **Value Objects**: immutable objects defined by their attributes, no identity (`WordCount`, `TextRange`, `ChapterTitle`).
- **Aggregates**: clusters of entities/value objects treated as a single unit with a root entity. All changes go through the aggregate root.
- **Domain Events**: facts that happened in the domain (`ChapterAdded`, `ManuscriptPublished`). Use past tense.
- **Commands**: express intent to change the system (`AddChapter`, `MergeScenes`). Use imperative.
- **Repositories**: abstractions for aggregate persistence — defined in the domain, implemented in the shell.
- **Domain Services**: domain logic that doesn't naturally belong to any single entity.

### Rules
- **Domain model must have zero infrastructure dependencies.** No database, no HTTP, no framework imports in the core.
- Protect aggregate invariants — no external code should bypass the aggregate root.
- Favor **small aggregates** — large aggregates create contention and bloat context.
- Domain events are the preferred way for bounded contexts to communicate.

---

## Context Engineering for AI

### Minimal Viable Context
- Smallest set of high-signal tokens that maximizes desired results.
- Summarize history, preserve architectural decisions, discard redundant outputs.

### Strategic Redundancy
- Repeat important information (purpose, constraints) in the **file header**.
- Place critical information at file **edges** (start/end) — addresses lost-in-the-middle.

### Standard File Header
```
//! # Module Name
//!
//! Purpose description.
//!
//! ## Invariants
//! - ...
//!
//! ## Design Decisions
//! - ...
```

---

## Anti-Patterns (avoid)

| Anti-Pattern | Problem |
|---|---|
| **Deep inheritance** | AI must trace multiple classes |
| **Magic / Convention over configuration** | Opaque to AI assistants |
| **Heavy metaprogramming** | Black boxes for the AI |
| **Implicit global state** | Breaks locality — inject dependencies |
| **God objects** | Too much context for any part |
| **Circular dependencies** | Dependency graphs the AI must load entirely |

---

## Review Checklist

### Locality
- [ ] Feature understandable in 3-4 files?
- [ ] File < 400 lines?
- [ ] Critical info at the start or end of the file?

### Separation
- [ ] Business logic separated from IO?
- [ ] Domain functions are pure?
- [ ] Commands and Queries separated?

### Expressiveness
- [ ] Types communicate intent without comments?
- [ ] Directory structure reveals the domain?
- [ ] Names use domain language?

### Documentation
- [ ] Non-obvious decisions documented with inline ADRs?
- [ ] Tests describe behavior as specification?
- [ ] Module purpose clear in the header?

### Contracts
- [ ] Boundaries have explicit interfaces?
- [ ] Dependencies point toward abstraction/stability?
- [ ] Implementations swappable without affecting contracts?

---

## Mandatory: Test-Driven Development (TDD)

**Every implementation in this project MUST follow the TDD cycle.** No exceptions.

### The Red-Green-Refactor Cycle
1. **Red**: Write a failing test that describes the expected behavior before writing any production code.
2. **Green**: Write the **minimum** production code necessary to make the test pass.
3. **Refactor**: Clean up the code while keeping all tests green.

### Rules
- **Never write production code without a failing test first.**
- Tests are written before implementation, not after.
- Each cycle should be small and focused — one behavior at a time.
- If a bug is found, write a failing test that reproduces it before fixing.
- The test suite must pass at all times on the main branch.

---

## Development Workflow

1. **Before**: Identify the vertical slice, review existing ADRs, check existing tests.
2. **During**: Follow TDD (red-green-refactor), pure core, expressive types, inline ADRs.
3. **Before commit**: Complexity metrics, file sizes, new ADRs, all tests passing.
4. **Code review**: Checklist above + "would the AI understand this change in isolation?"
