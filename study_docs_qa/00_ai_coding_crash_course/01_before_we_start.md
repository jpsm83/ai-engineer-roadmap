# AI Coding Crash Course — Before We Start — Q&A

Fast-reference notes for Matt Pocock's *AI Coding Crash Course* (AI Hero).
**Effort and model choice → Harness differences → Secrets.**

---

## Part 1 — Effort and model choice

**Question: Why not always use the biggest model at maximum effort?**
Cost and latency scale with both. A one-line rename does not need maximum reasoning, and using it there wastes time without improving the result.

**Question: How do you set effort in Claude Code?**
`/effort` sets reasoning depth for the session. `ultrathink` asks for deeper reasoning on that one turn and leaves the session effort unchanged. `think`, `think hard`, and `think harder` are ordinary prompt text.

**Question: When should you switch models mid-session?**
Switch when the task changes character: a stronger model for the plan, a lighter one for repetitive edits, then back for review. `/model` switches the model and the conversation continues.

---

## Part 2 — The harness

**Question: Why does the harness matter more than the model name?**
The same model behaves differently across products because the **system prompt**, tools, permissions, and context handling differ. Most surprises blamed on the model are harness differences.

---

## Part 3 — Secrets

**Question: What should you never share with the agent?**
API keys, tokens, passwords, customer data, or private repository contents. Redact secrets before posting logs or screenshots.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Effort | How much reasoning the model does before answering |
| `/effort` | Sets session reasoning depth |
| `ultrathink` | Deeper reasoning for one turn, without changing session effort |
| `/model` | Switches the model and keeps the conversation |
| Harness | Tools, system prompt, permissions, and context around a model |
| System prompt | Instructions the harness sends before your message |
| Secret | A key, token, password, or private payload you keep out of the session |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
