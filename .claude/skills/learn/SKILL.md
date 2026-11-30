---
name: learn
description: Learning mode. Generate self-check questions about the new concepts a feature or phase introduced, or review the user's answers, in docs/LEARNINGS.md. Use when the user wants to check what they learned.
argument-hint: "<F-NNN | phase-N | check>"
disable-model-invocation: true
---

# /learn – check what I learned

The user is a software engineer (Java/Angular background) learning AI engineering, Python and
React through this project. Most code here was written by agents, so the user may understand
it less deeply than code they typed themselves. This skill closes that gap.

Argument: $ARGUMENTS

## The file
`docs/LEARNINGS.md` is the user's learning log, versioned in the repo. The answers are the
user's own words: never edit them. If it doesn't exist, create it with the structure described in "Layout" and tell the user.

Layout (keep it when editing):
- intro (how to use, score legend ✅ 🟡 ❌), milestone table of the phases from `docs/ROADMAP.md`
- one `## Phase <n> – <name>` section per phase, containing `### What I learned`,
  `### Features` (one `#### F-<NNN> <title>` per feature) and `### Self-check`
- `## AI engineering (product side)` and `## Open questions` at the end
- each question: `**Q<n>. <question>**`, the question text, a `> **Background:**` block (see
  Mode 1, step 4), then `*My answer:*`, `*Review:*`, `*Corrected:*`

Keep the milestone table's status column in sync with `docs/ROADMAP.md` whenever you edit the file.

## Mode 1: generate questions (`/learn F-<NNN>` or `/learn phase-<n>`)
No argument → use the most recently finished feature (all tasks `done`).

1. **Find what's new.** Read the feature spec (or the roadmap items of the phase), the task
   files, the merged PRs and their review comments (`gh pr list --state merged --search
   "<task id>"`, `gh pr view <n> --comments`), and the code they changed
   (`git log --oneline --grep "T-<NNN>"`, `git show`). List the **concepts** that were new in
   this feature: technologies, patterns, agent or Claude Code features, and pitfalls that came
   up in reviews or retros (`docs/ideas.md`).
   **The goal is learning AI engineering**, so pick concepts in this order:
   1. **AI product concepts**: ingestion, chunking, embeddings, vector search, retrieval
      quality, prompts, LLM API, streaming, cost, prompt injection, evals. This includes how
      the feature prepares for or affects them, even if it has no AI code itself (e.g. why
      ingestion rejects duplicates).
   2. **Agentic engineering**: how agents, skills, hooks and the AI review behaved on this
      feature, and their failure modes as seen in PRs, reviews and retros.
   3. **General stack / software concepts**: only to fill up to 3 questions when 1 and 2 have
      too little that is new.
2. **Skip what's already covered.** Read `docs/LEARNINGS.md` and drop concepts that earlier
   questions already cover, unless this feature added a new angle.
3. **Write 3–5 questions**, numbered on from the last question in the file, under the feature's
   `#### F-<NNN>` heading (or the phase's `### Self-check`). Mix the types:
   - **Explain**: "Why …?" / "What is the difference between …?" (understanding, not recall)
   - **Predict**: "What happens if …?" (e.g. the DB is down, the input is empty, a test's mock
     changes)
   - **Relate**: compare with the Java/Angular equivalent where one exists
   - **Exactly one hands-on exercise**: a small change the user makes **by hand** and observes
     (e.g. "change the chunk size to 200 and compare the search results"). Say what to look
     for, not what they will see. The user reverts it or keeps it on a branch; never on `main`.
     Take it from category 1 or 2 when possible.
   Point every question to concrete files or PRs (`backend/src/backend/db.py`, PR #10), so the
   user can look it up afterwards. Leave `*My answer:*` empty.
4. **Add a `> **Background:**` block to every question**, so the user spends their time on
   the concept, not on decoding an unfamiliar stack:
   - 3–5 sentences explaining the **general** concept (what it is, why it matters), as a
     textbook would, independent of this repo.
   - Pointers: the files/PRs to read, one external doc link, and the Java/Angular equivalent
     where one exists.
   - **Never** say how or why this repo does it: the question asks the user to apply the
     concept to the code, and that application is what gets reviewed. If the background would
     answer the question, cut it back or change the question.
5. Tell the user how many questions you added and where. **Never write or hint at the answers.**

## Mode 2: review answers (`/learn check`)
1. Find every question that has an answer under *My answer* but no *Review* yet (also re-check
   answers the user wrote under *Corrected*).
2. Check each answer against the code, PRs and docs. Write under *Review*: a score
   (✅ correct and complete · 🟡 partly · ❌ missed the point), what was right, and what was
   wrong or missing, precisely and briefly. Tie it to evidence in this repo where possible.
   For a *Corrected* answer, add a short second review below it.
3. **Never change the user's answers.** Be honest: a 🟡 is more useful than a polite ✅.
4. Give the user a short score table and the one or two gaps most worth revisiting.

## Rules
- Only edit `docs/LEARNINGS.md`. No branch changes.
- When done, commit only that file on `main` (`docs: learn F-<NNN>` or `docs: learn check`)
  and tell the user to push. If you're not on `main` or the tree has other changes, don't
  commit; tell the user instead.
- Explanations go into reviews. If the user asks to be told an answer, explain it in the chat
  and suggest they write their own version under *Corrected*.
