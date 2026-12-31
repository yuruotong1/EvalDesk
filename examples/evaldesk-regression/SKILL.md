---
name: evaldesk-regression
description: Turn corrections in the current conversation into a reusable EvalDesk regression question for the skill involved. Use when asked to remember a fix, turn feedback into a test, or 把这次改法记成回归题. Ordinary edits alone are not permission to save.
---

# Remember a correction

Use only the selected task in this chat. Save when the user requests it or has explicitly enabled this behavior for the current project. Honor opt-outs immediately. Never browse other conversations, send data to a model, run an evaluation or change the original skill as part of capture.

1. Identify the skill that actually handled the work. Match its exact library ID with `list_skills`. Disambiguate project copies. If the user chose an umbrella workflow, bind to that entry.
2. Separate the initial request from later corrections. Keep short user excerpts or faithful summaries in order. Distinguish requirements, subjective preferences, added context and one-time changes. Apply the latest clarification to conflicting requests. Skip routine follow-ups and unconfirmed assistant suggestions. Never infer approval from silence.
3. Remove names, credentials, file paths, customer data and private links before writing. Include no attachments, tool logs, entire transcripts or full assistant responses. Describe a known mistake in one short sentence only if supported.
4. Make one question per distinct behavior. Keep the request intact when sufficient. When needed, adapt it with the smallest anonymous input that makes the correction testable. Keep the corrected behavior out of the question. State observable success in the grading guide. Allow equivalent answers. Mark a missing input with `gap` instead of inventing evidence or blaming the skill. A vague rejection needs clarification before grading.
5. Call `find_regressions` for this skill. For a matching task read its `id`, retain prior relevant corrections and send the full entry with its `id` and `revision` to `save_regression`. Otherwise create it. On a conflict re-read once. Never overwrite an unrelated edit.

Send `skill`, `topic`, `request`, ordered `corrections` (array of short strings), optional `before`, a self-contained `prompt`, a separate `rubric`, and `judging` (objective or subjective). Choose one `focus` from intent, context, coverage, evidence, calculation, format, wording or permission. If the correction generalizes, phrase an optional `principle` for future rewrites in your own words. Omit names, identifiers, numbers, examples, quoted answers and scoring instructions. Set `holdout` for checks excluded from rewrite feedback and leave their principle empty. Use `add=true` when authorized to create a regression question. A draft or missing input stays out of the plan.

If the MCP tools are unavailable, use `python3 scripts/capture.py` relative to this skill with JSON on standard input. Use command `skills`, `find` with skill and optional id, or `chat` with the save fields under `value`. The command field is named `cmd`. The local app must be running for this fallback. Do not put private values in command-line arguments.

Report what the new check verifies and whether it is in the plan or needs context. Include the returned ID. Do not claim it passed. If neither local route is available, return a compact unsaved draft in the conversation.
