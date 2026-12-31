# EvalDesk

EvalDesk is a local workspace for testing changes to AI skills. Build a weighted rubric, link questions to criteria, and compare runs against a saved version of the plan.

![EvalDesk rubric with categories, linked questions and scores](docs/rubric.png)

## Download

Choose a [portable release](https://github.com/yuruotong1/EvalDesk/releases/latest) for macOS (Apple silicon or Intel), Windows x64 or Linux x64. Extract the archive and launch **EvalDesk** on macOS, **EvalDesk.exe** on Windows or `./EvalDesk` on Linux. Python is bundled. The builds have no verified publisher signature or Apple notarization.

## Run from source

Use Python 3.9 or later. The web app and its local SQLite store use the Python standard library.

```sh
git clone https://github.com/yuruotong1/EvalDesk.git
cd EvalDesk
python3 -B desk.py --open
```

Open [127.0.0.1:18767](http://127.0.0.1:18767) if the browser does not launch. Press Ctrl+C to stop the server. The two sample plans use fictional notices. No model account is required to edit them.

1. Open **Review short notices**. Expand **Accuracy** and click a criterion to see its questions.
2. Open **Skills** and import [the example skill](examples/notice-review/SKILL.md). You can also choose a local skill. A standalone skill gets its own folder.
3. Return to the sample plan and click **Link skill**. Save a snapshot before making changes.
4. Use **Record score** for a manual run, or **AI Studio** to choose an installed agent. Check the scope and estimated usage before starting.
5. In **Runs**, inspect individual ratings and compare the lowest round across revisions. The [workflow guide](static/article.html) explains how to build a regression set.

## Learn from an actual correction

In the chat where you corrected a skill, ask your connected assistant to remember the change.

> EvoDesk Turn this correction into a regression question for the skill I used. Update it if it already exists. Do not run it.

Reconnect the **Full access** MCP client once after upgrading. Clients that support local skills can also install the [optional companion skill](examples/evaldesk-regression/SKILL.md) by copying its entire folder into their skills directory. The included fallback script uses Python 3.9+ and the running loopback app. Set `EVALDESK_PORT` to match your local port if needed. The MCP server can save records with the browser closed.

1. The assistant summarizes only the selected task and explicit corrections, in order. It resolves the exact skill with `list_skills`, checks `find_regressions` and calls `save_regression`. Supply the ID and revision to update the same question. Use `add=true` for an authorized addition to the skill’s dedicated regression plan.
2. Open **Regressions** in the sidebar or on the skill. You can also enter a request and corrections here without a chat client. Inspect the self-contained question and separate scoring guide. Use **Missing context** for missing files, conflicting requirements or vague feedback. These entries stay in drafts. If another window has changed a question in the plan, detach the note to preserve that edit.
3. Choose **Objective** for a verifiable outcome or **Subjective** for a preference. A new plan assigns 60 points to the requested outcome and 40 to the correction. Its defaults are two rounds, a pass mark of 95 and a minimum of 85 per criterion. The rubric and thresholds remain editable.
4. Open **AI Studio** to evaluate or improve a private copy. During optimization the rewriter gets counts by focus and optional general principles for missed checks. The original request, individual questions, answer keys and past responses are excluded from that rewrite step. **Test only** cases are still answered and graded but give no rewrite feedback. The loop also stops if no eligible feedback remains or if the same feedback recurs without a score increase. Review a passing candidate before applying it.
5. Return to **Regressions** for each question’s last matching result, skill version and candidate number. Editing a question prevents its old result from being shown as current. Previous versions remain under **History**.

There is no chat-history crawler. Your chat client chooses what to send to the local workspace. Exclude private data before saving. Basic pattern masking cannot reliably remove identifying details. The local database contains the notes. Plan exports include the replay prompt and grading guide, which can quote your corrections. Deleting a linked note removes the current question, while earlier plan versions and runs remain. Capturing a correction by itself never invokes a model. A subsequent evaluation or optimization may send data to a paid provider.

## Shared rules

Open **Shared rules** in the sidebar and choose **New rule**. Give the requirement a name and write the grading instructions once. To reuse it, open a plan and choose **Link rules** for all questions, or edit a category, criterion or question and expand **Shared rules**. You can also create a rule directly in the picker.

Category rules apply to descendants. The grader receives each linked rule once per question, including its scope. Shared rules do not create extra points or appear in the task sent to the skill. The library lists the plans and items that use each rule.

An edit saves a new revision of every linked plan. Runs in progress and historical results keep their original rules. Unlink a rule before deleting it. Exported plans include the text of linked rules. When restoring or importing an older definition, EvalDesk preserves it as a separate rule if the current version differs.

## How scores work

The scorecard counts each question once across all rounds. Filter by status or expand a question for its round scores and grading reasons. A question passes when all rounds pass. Its score is the lowest graded round, weighted by the applicable criteria. Standalone checks have no points. Provisional scores use the criteria graded so far. During optimization, use the version selector to compare revisions with the original.

Only leaf criteria carry weight. The rubric must total 100 points and every weighted criterion needs a question. A criterion earns its weight multiplied by its mean rating divided by 100. Minimums, required checks and confirmed critical issues can block a pass even when the total is high enough. Criteria with “clarity” in the name use the configured clarity thresholds.

High-priority subjective deductions go to the reviewer for confirmation. Dismissing a false positive keeps the original rating in the report. An independent check looks for instructions tailored to the test. A confirmed violation caps the score at 59. Automated grades are estimates. EvalDesk does not publish your skills.

### Review writing preferences

Edit a category or criterion in **Rubric** and choose **Grading type**. A child inherits the parent setting. A question can override its criteria or follow each one for mixed requests. Unspecified roots keep the existing subjective review behavior.

- **Objective** uses the score and required checks directly, even in a high-priority category. It skips manual review and style preferences.
- **Subjective** lets the grader consider personal preferences for the same plan, skill and criterion. Explicit requirements take precedence. Low-priority deductions are scored automatically.
- For a high-priority text deduction, open **Review findings → Compare A/B**. This sends the prompt, response, criterion and scoring guide to the run's provider for an alternative. Model charges may apply. The pair is saved locally in random order. Select a response to preview the decision, then **Save choice**. Selecting the original removes that deduction. Selecting the rewrite confirms a critical issue and fails the round. **Review directly** keeps the previous controls available without calling a model.

Edit the suggested preference or uncheck **Remember** before saving. **Rubric → Review preferences → Manage** shows votes, allows manual entries and can forget a preference. New runs take a snapshot of up to 24 preferences per criterion, including the eight most recent and then frequently chosen ones. Only matching subjective criteria receive these short notes and counts in the grading prompt. The answering model gets no preference history. Preferences stay separate from exported plans. Forgetting a preference leaves existing runs and their saved comparisons intact.

## Agents and editing

The app can invoke Codex, Claude Code or CodeBuddy via a locally installed and authenticated CLI. Compatibility depends on the installed CLI version. Claude and CodeBuddy support is experimental. The runner evaluates the text of SKILL.md. It does not run the skill’s bundled scripts or verify a full document rendering.

**Edit in chat** can link a skill to an existing conversation. Local Codex navigation uses macOS. ChatGPT and Claude links open in a browser. WorkBuddy supports copying instructions. Opening a chat does not send messages or upload files.

## AI Studio

Add an OpenAI-compatible Chat Completions endpoint in **Models**. Enter its base URL and optional API key. Click **Fetch models** to load the provider catalog, filter by name and select several models at once. The bulk checkbox applies to the current filter. **Save** updates the list shared by AI Studio and evaluation runs. Use **Edit model IDs manually** if the provider has no compatible model list. Catalog entries may need additional permissions or a different API. Use HTTPS or a loopback HTTP server. **Test connection** sends a short message. Keys stay in a private, unencrypted `model-profiles.json` file in the local data directory. Exclude this file from backups you share.

Use **Default model** in **Models** to select a model or installed agent once for all plans in this browser.

Open a plan and choose **Rubric → Optimize rubric** to review proposed changes to categories and weights. Existing IDs, question links and priority levels are preserved. Under **Questions → Generate questions**, choose the scoring area and count, then select drafts to add. These requests send skill text, scoring criteria, topic counts and recent scores to the selected provider.

In **AI Studio**, select the plan. **Evaluate once** runs all configured rounds. **Optimize until passed** uses the same requirements and allows one to five rewrites. EvalDesk measures the original first and fully retests each candidate. Rewrites use aggregate results or the regression feedback described above. Critical subjective findings require your decision. When the plan passes and meets the target, review the diff before updating the original local SKILL.md. Originals are backed up under `skill-backups/`. Imported and managed skills support candidate download only. Scoring a copy never publishes it.

If a grading or independence response is malformed, EvalDesk retries that request after one second and again after two seconds. The original answer and completed grades are preserved. After three invalid responses the run pauses. Call estimates exclude retries, which may incur provider charges.

## MCP

Open **MCP setup** and copy the single **Full access** configuration into a trusted local stdio client. Reconnect and use `EvoDesk` followed by a space and a request in a connected chat. The name helps the agent select the tools. It does not connect a web chat to your computer by itself.

- `EvoDesk Remember the change I requested in this chat as a regression question.`
- `EvoDesk List my skills and identify any missing evaluation plans.`
- `EvoDesk Draft five edge cases for the Review short notices plan. Show them before saving.`
- `EvoDesk Add three distinct questions to Review short notices and link them to scoring criteria.`
- `EvoDesk Evaluate Review short notices using Codex. Show me the scope first.`
- `EvoDesk Show the current progress and explain any points lost in the last completed run.`

The chat agent drafts questions. The bridge reads skill definitions, manages plans, criteria, questions and runs, and supports snapshots, deletion and version recovery. Keep this connection away from the agent answering questions because it can read grading guides. Existing clients retain their previous scope until reconfigured.

Keep the web service running for evaluation commands. Link a skill first, then use `evaluation_status` for readiness, revision, digest and agents. With permission to use the selected provider, `start_evaluation` starts the run. Use the returned job ID with `evaluation_status` or `control_evaluation` to check progress, pause, resume or cancel a paused run. Review critical findings personally in the app.

## Privacy and storage

- Bind only to the local loopback interface. The app has no multi-user authentication. Never expose the port publicly.
- The library discovers skill files in local agent folders and projects under `~/Documents/{ChatGPT,Codex,Claude,WorkBuddy,CodeBuddy}`. Save a project skill as `skills/<name>/SKILL.md`. Return to Skills or click Refresh to rescan local files. Cloud-only skills must be exported and imported. The chat picker reads recent titles and IDs from the local Codex index. Links, imported skills, snapshots, and results belong to your local installation.
- New installs store data in `~/Library/Application Support/EvalDeskCommunity` on macOS, `%LOCALAPPDATA%\EvalDeskCommunity` on Windows and `$XDG_DATA_HOME/evaldesk-community` (default `~/.local/share/evaldesk-community`) on Linux. Existing databases keep their original location. Set `EVALDESK_HOME` to use a different directory and `EVALDESK_PORT` to choose another port. Keep the data folder outside the repository.
- Automated evaluation sends the skill text, prompts, responses and scoring information to the selected provider across separate calls. This may consume paid quota. Review all content, CLI permissions, exports and MCP clients before using sensitive data. Use only trusted skills and an isolated environment.
- Stop the server before backing up the data directory. A plan export includes its questions, rubrics and result summaries. Per-question run data stays in the local database.

## Development

```sh
python3 -B -m unittest discover -s tests
```

Tests use temporary databases and simulated model responses. The optional MCP integration test needs the Python `mcp` package. No live model calls are required.

## License

[MIT](LICENSE)
