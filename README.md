# EvalDesk Skills

Design a skill on a canvas, give its Markdown to an agent, then compare the reported steps with the plan.

**Source preview.** This branch focuses on the Skills library, the workflow editor and the execution monitor. The previous evaluation workspace and MCP server remain available in the [1.x releases](https://github.com/yuruotong1/EvalDesk/releases). Existing evaluation data stays on disk.

## Quick start

From the repository root, run the following command with Python 3.10 or newer.

~~~sh
python3 -B desk.py --open
~~~

On Windows, use `py -3 -B desk.py --open`. The app opens [the local workspace](http://127.0.0.1:18767/) in your browser. Keep the terminal open and press Ctrl+C to stop. The frontend is included. No model or API key is needed.

## Try it

1. Open [the example](http://127.0.0.1:18767/?example=1). The first step gathers release notes. Two checks can run in parallel. The last step waits for both.
2. Click **Monitor** and **Try sample result**. The example uses a synthetic response and does not run an agent. Click a step to see the matching line. **Edit this step** returns to its instruction.
3. Choose **New skill** to start with a blank, sequential or parallel template. Click the skill title to edit its description and machine-readable ID.
4. Use the sidebar to search, organize or import skills. Existing skill files are read-only. **Make editable copy** starts a local draft. Check the extracted steps when adapting older documents. A general document outline shows reading order only, and an editable copy contains the selected workflow text. Original scripts and files stay with the source skill.
5. Click **Save skill** to persist a skill and its positions. A draft belongs to the current browser tab. Save before closing it. The menu beside Save lets you download SKILL.md, make a copy or archive a saved canvas skill.

## A small Markdown format

Each step has a numbered heading, a line of prerequisite numbers and a short instruction. Chinese and English headings are supported. The canvas uses the actual links for numbering and keeps coordinates out of the instructions.

~~~markdown
---
name: check-a-draft
description: "Use this to review a short article before publication."
---

<!-- skill-flow:v1 -->

# Check a draft

Wait for all prerequisites. Independent steps can run in parallel.

## 1. Read the draft
> After: none

Identify the claim and the intended audience.

## 2. Check the facts
> After: 1
> Expected output: Source notes

List any claims that lack a source.

## 3. Check the wording
> After: 1 | Background

Flag phrases that might confuse the audience.

## 4. Deliver the review
> After: 2, 3

Combine the two checks in one short reply.
~~~

Omitting a prerequisite line uses the previous step by default. Use “none” for an independent starting step. **Run in background** allows unrelated work to continue. Every downstream step with an incoming link waits for its input. These instructions describe the requested scheduling to the agent. The agent controls actual execution.

To link steps, drag a bottom dot to another step’s top dot, or choose **Edit links**. Select a line to disconnect it. Deleting a step reconnects the surrounding steps. **Undo**, **Redo**, **Auto arrange** and **Fit workflow** are available on the canvas. Moving cards alone changes the layout. The shortcuts are Command/Ctrl-S to save on the canvas, Command/Ctrl-Z to undo, Shift-Command/Ctrl-Z to redo and Escape to close a panel.

## Understand the monitor

- **Paste AI result** works locally. Select **Map to steps** to inspect an existing response. **Copy skill with receipt format** adds a short request to report step statuses at the end of a reply. Paste that text and the task into your chosen chat. Return the reply to the monitor.
- **Start & copy instructions** creates a local listener for one workflow version. Paste the copied instructions and task into a trusted agent on this computer that can run the included loopback command. The page updates as reports arrive. This button does not execute the skill or read conversations. A remote agent without access to your computer can use text receipts instead.
- Text reports use one line per step. Write the step number and state in double brackets. A short explanation may follow.

~~~text
[[1:done]] Read the brief.
[[2:running]]
[[3:skipped]] The user excluded this check.
[[4:failed]] The source file was unavailable.
~~~

**Done**, **Skipped**, **Failed** and **Running** describe what was reported. The agent can be mistaken. **Possible** marks a text match from a distinctive phrase, title, or optional expected output. **Unconfirmed** means the response does not establish the state. A missing report cannot establish a skipped step.

Overlapping reports and late prerequisites are shown for live runs. Reports can arrive late or out of order. Inspect the timeline before revising the skill. A live run closes when every step has a final status, when you select **Stop listening**, or after 12 hours. **Recent runs** lists local reports for this exact skill version. Changes to titles, instructions, prerequisites or expected outputs give a different version. Repositioning cards does not.

## Local data

This build serves the UI and all dependencies from the loopback interface. No model calls, external scripts, analytics, evaluation plans or background conversation scans are used. Actions such as copying instructions, exporting files and opening an explicitly selected agent link are user-controlled. Inspect the contents before sharing.

Set `EVALDESK_HOME` to choose a data folder and `EVALDESK_PORT` to use another port. The default data folders are

- macOS — `~/Library/Application Support/EvalDeskCommunity`
- Windows — `%LOCALAPPDATA%\EvalDeskCommunity`
- Linux — `$XDG_DATA_HOME/evaldesk-community` or `~/.local/share/evaldesk-community`

Saved copies use `flow-skills`, archived copies use `archived-flows` and imported files use `library`. The local database holds folders, optional chat links, and live report history. Existing unrelated data is left in place. A linked Codex chat can be chosen from its local title index when you open the link dialog.

Pasted results stay in the current editor memory. Live reports store step titles, status changes, timestamps and any short notes sent by the reporting client. The per-run token authorizes reports to that run only. Keep it private. The plain skill download never includes the live token, report history, or card positions.

## Development

The canvas uses [React Flow](https://github.com/xyflow/xyflow) and [Dagre](https://github.com/dagrejs/dagre). Run the service tests from the repository root. To edit the frontend, use Node.js and pnpm in the frontend directory.

~~~sh
python3 -B -m unittest discover -s tests
cd frontend
pnpm install --frozen-lockfile
pnpm test
pnpm run build
~~~

Distributed under the MIT license. See LICENSE and THIRD-PARTY-NOTICES.txt.
