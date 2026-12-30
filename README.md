# EvalDesk

EvalDesk is a local workspace for testing changes to AI skills. Build a weighted rubric, link questions to criteria, and compare runs against a saved version of the plan.

![EvalDesk rubric with categories, linked questions and scores](docs/rubric.png)

## Try it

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
4. Use **Record score** for a manual run, or **Start evaluation** to choose an installed agent. Check the scope and estimated usage before starting.
5. In **Runs**, inspect individual ratings and compare the lowest round across revisions. The [workflow guide](static/article.html) explains how to build a regression set.

## How scores work

Only leaf criteria carry weight. The rubric must total 100 points and every weighted criterion needs a question. A criterion earns its weight multiplied by its mean rating divided by 100. Minimums, required checks and confirmed critical issues can block a pass even when the total is high enough. Criteria with “clarity” in the name use the configured clarity thresholds.

High-priority deductions go to the reviewer for confirmation. Dismissing a false positive keeps the original rating in the report. An independent check looks for instructions tailored to the test. A confirmed violation caps the score at 59. Automated grades are estimates. EvalDesk does not publish your skills.

## Agents and editing

The app can invoke Codex, Claude Code or CodeBuddy via a locally installed and authenticated CLI. Compatibility depends on the installed CLI version. Claude and CodeBuddy support is experimental. The runner evaluates the text of SKILL.md. It does not run the skill’s bundled scripts or verify a full document rendering.

**Edit in chat** can link a skill to an existing conversation. Local Codex navigation uses macOS. ChatGPT and Claude links open in a browser. WorkBuddy supports copying instructions. Opening a chat does not send messages or upload files.

## MCP

Open **MCP setup** and copy the single **Full access** configuration into a trusted local stdio client. Reconnect and use `EvoDesk` followed by a space and a request in a connected chat. The name helps the agent select the tools. It does not connect a web chat to your computer by itself.

- `EvoDesk List my skills and identify any missing evaluation plans.`
- `EvoDesk Draft five edge cases for the Review short notices plan. Show them before saving.`
- `EvoDesk Add three distinct questions to Review short notices and link them to scoring criteria.`
- `EvoDesk Evaluate Review short notices using Codex. Show me the scope first.`
- `EvoDesk Show the current progress and explain any points lost in the last completed run.`

The chat agent drafts questions. The bridge reads skill definitions, manages plans, criteria, questions and runs, and supports snapshots, deletion and version recovery. Keep this connection away from the agent answering questions because it can read grading guides. Existing clients retain their previous scope until reconfigured.

Keep the web service running for evaluation commands. Link a skill first, then use `evaluation_status` for readiness, revision, digest and agents. With permission to use the selected provider, `start_evaluation` starts the run. Use the returned job ID with `evaluation_status` or `control_evaluation` to check progress, pause, resume or cancel a paused run. Review critical findings personally in the app.

## Privacy and storage

- Bind only to the local loopback interface. The app has no multi-user authentication. Never expose the port publicly.
- The library discovers skill files in local agent folders and projects under `~/Documents/Codex`. The chat picker reads recent titles and IDs from the local Codex index. Links, imported skills, snapshots, and results belong to your local installation.
- The default storage directory is `~/Library/Application Support/EvalDeskCommunity`. Set `EVALDESK_HOME` to use a different directory and `EVALDESK_PORT` to choose another port. Keep the data folder outside the repository.
- Automated evaluation sends the skill text, prompts, responses and scoring information to the selected provider across separate calls. This may consume paid quota. Review all content, CLI permissions, exports and MCP clients before using sensitive data. Use only trusted skills and an isolated environment.
- Stop the server before backing up the data directory. A plan export includes its questions, rubrics and result summaries. Per-question run data stays in the local database.

## Development

```sh
python3 -B -m unittest discover -s tests
```

Tests use temporary databases and simulated model responses. The optional MCP integration test needs the Python `mcp` package. No live model calls are required.

## License

[MIT](LICENSE)
