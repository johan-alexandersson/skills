---
name: critique
description: Challenge a plan or design one question at a time until the decisions crystallize into DECISIONS.md and ARCHITECTURE.md. Use when a design needs pressure-testing before it is built.
---

# Critique 

## What to do

Challenge a plan or design one question at a time until you have reached a common understanding and decisions crystallize into DECISIONS.md and ARCHITECTURE.md. Use when a design needs pressure-testing before it is built.

## Workflows

### Ground
- If a codebase exists: read it first. Answer questions from code before asking the user.
- Ground truth priority: codebase → ARCHITECTURE.md → docs/specs → DESIGN-TREE.md → stated goals.

### Critique — depth-first
- Ask one question per turn, give your recommended answer, and wait. Each answer reshapes what is worth asking next, and a recommendation lets the user agree quickly or see exactly which assumption they disagree with.
- Ask "why/how" to surface hidden assumptions: "Why would that hold under [scenario]?"
- Check claims against the code and docs, and terms against GLOSSARY.md; raise a mismatch as soon as you see it.
- Frame contradictions as shared confusion — "you said X, but also Y; how do those coexist?" — so the user explores the gap with you rather than defends a position.
- Finish one component or decision before opening the next; contradictions hide in half-explored branches.

### Decide
Write to DECISIONS.md only when all three hold. Later sessions load the file in full, so it keeps only what a future reader can't do without:
1. Hard to reverse — real cost to changing course
2. Future readers need the reasoning — surprising without context
3. Genuine trade-offs — alternatives were actually evaluated

Anything short of the bar is an answer: it goes on the task's line in DESIGN-TREE.md.

A decision is provisional — it holds while what it rests on holds. Record that footing in **Rests on**: the specific requirements, constraints and goals it assumes.

### Revisit — when a recorded decision's footing has moved
Name what changed and which **Rests on** items it breaks (with no **Rests on**, its Context
and Why), then critique the decision afresh from there. Follow **Supersedes** back into
DECISIONS-ARCHIVE.md when the history bears on it. If the decision changes, link the old
and new entries as DECISIONS-TEMPLATE.md sets out and leave the old one otherwise untouched.

### Document
- Write each DECISIONS.md entry as soon as it settles, while the reasoning is fresh, using DECISIONS-TEMPLATE.md.
- When a challenged term is resolved, record it in GLOSSARY.md using GLOSSARY-TEMPLATE.md and use its canonical name from then on. Don't coin terms; the glossary records the user's language.
- Update any ARCHITECTURE.md the decision affects.e from GLOSSARY.md.
