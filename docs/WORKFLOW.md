# Development Workflow

How work moves from an idea to done. Applies to people and AI agents alike.

## The documents and what each one is for

| File | Purpose | Updated when |
|---|---|---|
| [PRODUCT.md](PRODUCT.md) | What we build, for whom, domain terms | Scope or client needs change |
| [ROADMAP.md](ROADMAP.md) | Phases, goals, exit criteria, status | A phase starts or ends; new "later" items |
| `phases/phase-N-*.md` | Tasks with acceptance criteria, status and evidence | Every time a task changes state |
| `decisions/NNNN-*.md` | Decisions and their reasons (ADRs) | A decision is made or reversed |
| `reviews/*.md` | Audits; the source of findings (`R-xx`) | Each review |
| [../CHANGELOG.md](../CHANGELOG.md) | Changes users or operators will notice | A task is done |
| [../CLAUDE.md](../CLAUDE.md) | Agent rules, commands, traps | A rule, command or trap changes |

## Life cycle of a task

1. **Capture.** A problem arrives as a review finding, a bug, or a client request. Give it a home: a task in the current phase file, or an item under "Later" in the roadmap.
2. **Specify (Definition of Ready).** The task has an ID (`P0-03`), the problem with evidence (`file:line` or finding `R-xx`), the intended change, testable acceptance criteria, and a test plan.
3. **Build.** On the phase branch (`phase-0/stop-the-bleeding`). Make the smallest change that meets the criteria. No drive-by refactors; record them as new tasks instead.
4. **Verify.** A test for every acceptance criterion (or a written manual check for UI-only behaviour). Full backend suite green, `tsc --noEmit` clean, no new lint errors. Paste the command and result into the task's **Evidence**.
5. **Review.** Self-review against the checklist below, then a person reviews the diff or PR.
6. **Document.** Set the task to done, add a CHANGELOG entry, write an ADR if a decision was made, update CLAUDE.md if a rule or command changed.
7. **Release.** Merge to `main` after review, deploy, apply migrations, and move CHANGELOG "Unreleased" under a version heading.

Status markers used in phase files: `[ ]` to do · `[~]` in progress · `[x]` done · `[-]` deferred or dropped (say where it went).

## Definition of Done

- [ ] Every acceptance criterion is met and has a test or a written manual check
- [ ] `pytest` green; `npx tsc --noEmit` clean; no new ESLint errors
- [ ] None of the six rules in CLAUDE.md is broken
- [ ] Phase file and CHANGELOG updated; ADR written if a decision was made
- [ ] Any schema change has a migration file and a CHANGELOG note for operators

## Review checklist (legal safety first)

- Does any new text say something is verified, clear, marketable or approved? Who verified or approved it?
- Can anything reach the bank without an advocate action?
- Does it work with Tamil text, and with scanned pages?
- When something fails, does the user see it, or does it degrade silently?
- Are tokens, keys or client data in URLs, logs or the repo?
- Is data from one chamber reachable by another?

## Branches and commits

- One branch per phase: `phase-N/<slug>`. If several people share a phase, branch per task: `phase-0/P0-03-ec-period`.
- Conventional Commits with the task ID: `fix(report): P0-01 conclusion follows the chosen opinion`.
- One task per commit where practical, so each can be reviewed and reverted alone.

## Working with AI agents

- Start each session with: *"Read CLAUDE.md and docs/phases/<current phase>.md, then work on <task ID>."*
- One task per prompt. The agent updates the phase file as it goes.
- An agent may not mark a task done without pasting test evidence.
- Agents propose commits; people approve commits, merges and deploys.
- When an agent finds a new problem, it records a task or a roadmap item. It does not fix it silently in the same change.
