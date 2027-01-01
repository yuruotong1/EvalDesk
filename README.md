# EvalDesk Skills

Design a skill on a canvas, delegate each step to a separate subagent, and sync the workflow to local agents on save.

**EvalDesk 2.x** focuses on the Skills library, the workflow editor and the execution monitor. The previous evaluation workspace and MCP server remain available in the [1.x releases](https://github.com/yuruotong1/EvalDesk/releases). Existing evaluation data stays on disk.

## Quick start

From the repository root, run the following command with Python 3.10 or newer.

~~~sh
python3 -B desk.py --open
~~~

On Windows, use `py -3 -B desk.py --open`. The app opens [the local workspace](http://127.0.0.1:18767/) in your browser. Keep the terminal open and press Ctrl+C to stop. The frontend is included. No model or API key is needed.

## Automatic app updates

Save drafts, stop your old service with Ctrl+C and extract a release with the updater once. Launch it on the same computer with the same data folder. Use the same shortcut or command for future versions. Saved skills, agent links, folders and history stay in the local data folder.

- Portable builds and the Python download check the [latest stable GitHub release](https://github.com/yuruotong1/EvalDesk/releases/latest) on startup and every six hours. Each release contains the complete app. An installation on 1.0 with this updater can go straight to 4.0 without downloading 2.0 or 3.0. Versions are compared numerically. The client never selects a downgrade, draft or prerelease.
- Network requests run in the background. An interrupted download retries after 15 minutes while automatic updates are on. The service resumes a partial file when GitHub supports byte ranges. It starts over if the file changes or the server only supports full downloads. Skills, tokens, chat text and preferences stay on your computer.
- A notice appears only after the entire package has been downloaded, verified and test-extracted locally. **Restart & update** works offline. Save drafts and finish any live runs first. **Later** dismisses the notice. The version button at the bottom of the sidebar keeps the update available. A verified package also installs on the next normal launch. There is no timed restart.
- Click the version for **Automatic updates** or **Check now**. Turning off automatic updates stops scheduled checks. Manual checks also run quietly. The switch leaves previously verified downloads in place.
- On restart the launcher checks the package again and starts the new app on the same port. Once it responds with its expected version, EvalDesk replaces the program files listed in the installation inventory. Unrelated files stay in place. A locked, locally edited or read-only installation can use the verified local cache. If startup fails, the launcher restores the previous working app and skips the failed release until a retry or a newer release. Start with `--no-update` or `EVALDESK_NO_UPDATE=1` to use the files in the current installation without cached updates or GitHub checks.

The release channel uses HTTPS, GitHub asset digests, `SHA256SUMS.txt`, the platform and version inside the download, and the per-file inventory in `INSTALL.json`. This trusts the GitHub repository and its publishers. There is no independent publisher signature. Keep the data directory private. The `updates` subfolder holds partial downloads, settings and up to two verified packages for recovery.

Git checkouts run your working tree by default. Add `--auto-update` to opt in for a launch. Downloaded builds run separately and never overwrite the checkout.

## Try it

1. Open [the example](http://127.0.0.1:18767/?example=1) and click **Subagents**. The first worker gathers release notes. Two workers check features and fixes in parallel. The last worker waits for both.
2. Click **Monitor** and **Try sample result**. The example uses a synthetic response and does not run an agent. Click a step to see the matching line. **Edit this step** returns to its instruction.
3. Choose **New skill** to start with a blank, sequential or parallel template. Click the skill title to edit its description and machine-readable ID.
4. Use the sidebar to search, organize or import skills. The editor opens existing agent files as read-only. **Make editable copy** starts a local draft. Check the extracted steps when adapting older documents. A general document outline shows reading order only, and an editable copy contains the selected workflow text. Original scripts and files stay with the source skill.
5. Click **Save skill** to persist a skill and its positions. A draft belongs to the current browser tab. Save before closing it. The menu beside Save lets you download SKILL.md, make a copy or archive a saved canvas skill.
6. Click **Sync**, select the agents you use and choose **Enable sync**. Each save updates those destinations.

## View a workflow on your phone

1. Connect your phone and computer to the same trusted private Wi-Fi. Keep the computer awake and EvalDesk running.
2. Open a canvas skill or the example. Click **Phone** in the upper right. Check the title. By default the phone sees the step titles, dependencies, background flags and the latest run's status for this version. Enable **Include step instructions and expected outputs** only if you want to share that additional text.
3. Click **Show QR code** and scan it with the phone's camera within five minutes. Alternatively, enter the displayed address in the phone browser and type the eight-digit code. The QR code is generated on the computer. One browser session can pair. Five incorrect attempts close the listener.
4. Follow the steps in the phone's vertical list. **Monitor** on the computer can start a live run before or after pairing. Status updates every few seconds. Pasted answers and sample results stay in the desktop browser. Changes to the workflow require a new share.
5. Click **Phone → Stop sharing** to disconnect. Closing the dialog leaves sharing active. It ends automatically 30 minutes after pairing or when EvalDesk exits or restarts. Pair again if you close the phone tab or its network address changes.

**Use only on trusted Wi-Fi.** The temporary phone site uses unencrypted HTTP. Anyone able to intercept traffic could see the shared information or pairing credentials. Keep secrets out of shared text and avoid guest or public Wi-Fi, router port forwarding and public tunnels. The viewer has no controls for editing, syncing, updates, starting agents or reporting progress. It cannot browse files, other skills, chats, run notes or tokens.

If scanning fails, try the displayed address and code in Safari or Chrome. If the page will not open, check that both devices can reach each other and that EvalDesk has local network access. With multiple adapters or a VPN, open **Computer address** before sharing and enter the computer's Wi-Fi IPv4 address. On macOS, find it in **System Settings → Wi-Fi → Details → TCP/IP**. A guest network with device isolation will block this connection.

## Delegate one step per subagent

New canvas skills and the example have **Subagents → One subagent per step** enabled. To upgrade an older skill, turn it on and save. To restore the original execution mode, turn it off and save. An existing agent file first needs an editable canvas copy.

The main agent keeps the user's goal and the results by step number. It launches a fresh worker for each ready step, passing just that step's instruction, expected output, relevant user constraints and verified direct inputs. The main agent checks each result before releasing dependents. It combines the final outputs and reports any blocked work.

| When | What the main agent does in the example |
| --- | --- |
| Start | Launch worker 1 to gather changes. |
| Step 1 succeeds | Launch workers 2 and 3 before waiting for either. |
| Only step 2 has finished | Keep step 4 waiting. Other tasks that need only step 2 can start. |
| Steps 2 and 3 both succeed | Give both results to a new worker for step 4. |
| Step 2 fails or is skipped | Leave step 3 running. Skip step 4 and explain the missing input. |

Each group in **Dispatch plan** lists its own prerequisites. Parallel groups use as many free worker slots as the host allows. Background tasks follow the same input rules. Click a row for **Copy brief** or **Edit step**.

### Run an installed skill

Saving, copying, downloading or syncing a delegated skill includes the main-agent instructions and a dispatch list in `SKILL.md`. The list is generated from the links. Edit the canvas or the numbered steps and their prerequisite lines to change it. The installed skill can run with EvalDesk closed. Use **Copy request for installed skill** in **Subagents** after syncing, or ask your agent directly.

> Use $release-notes for the changes below. Launch a fresh subagent per step and run ready branches in parallel.

Include your actual task inputs. Your chosen host must support and permit subagents. If delegation is unavailable, the instructions tell the main agent to stop and explain. The host controls execution. The file alone cannot enforce tool use.

### Let EvalDesk release ready steps

Use **Monitor → Start & copy dispatch** to give your main agent a run-specific request without pasting the full workflow. Paste it with the task into a trusted agent that can reach this computer's loopback service, run local commands and launch subagents. Keep EvalDesk running. This is an alternative to invoking the installed version for that task.

1. The main agent requests work up to its free capacity. The service reserves ready steps in one transaction and returns those tasks. Each task includes the numbers of the prerequisite results the main agent must supply.
2. **Ready** means prerequisites have succeeded. **Assigned** means the main agent has claimed the task. **Running** means the main agent has reported launching a worker. The service rejects early completions and never releases a merge until all its inputs have succeeded.
3. Each **Done** report can immediately unlock downstream tasks. A failure or skip blocks all its descendants. Independent branches continue. Open a skipped step to see the blocking step.
4. **Stop dispatch** revokes access to the queue. Cancel running workers in the host agent. To recover after an interruption, open **Monitor** for the same workflow version and use **Copy dispatch request** in the original agent conversation. Reconcile existing workers and results before launching more.

EvalDesk schedules assignments, while the host launches the actual workers. Monitor shows the host's reports and cannot independently verify tool calls. Only the main agent should receive the private run token. The dispatch protocol sends step status and free capacity back to EvalDesk. Inputs and worker results stay with the host.

## Sync to local agents

Run EvalDesk on the computer where your agents look for skills. The local Python service writes the files. A browser connected to a service on another machine would update that machine's folders.

Select destinations once per skill. Enabling sync immediately installs the **last saved version** and remembers the selection across restarts. Edit the original in **My skills** or click **Edit on canvas** from a linked copy. Saving the canvas or its Markdown updates the selected files. Drafts stay in the browser. Some agents may require a new session or restart to detect a skill.

| Destination | File in your home directory |
| --- | --- |
| Codex Personal | `~/.codex/skills/<skill-id>/SKILL.md` |
| Claude | `~/.claude/skills/<skill-id>/SKILL.md` |
| WorkBuddy | `~/.workbuddy/skills/<skill-id>/SKILL.md` |
| CodeBuddy | `~/.codebuddy/skills/<skill-id>/SKILL.md` |
| Shared | `~/.agents/skills/<skill-id>/SKILL.md` |

Choose **Shared** if your Codex installation or another agent uses the shared skills directory. If an agent reads both directories, select just one to avoid duplicate entries. Sync writes only `SKILL.md`. It leaves scripts and assets in place and excludes canvas positions, chat links, run history and tokens.

- **Check again** refreshes the file status. **Sync now** retries a failed update or restores a missing copy.
- **Conflict** means a different file already exists or the local copy changed independently. EvalDesk skips that destination and continues with the others. To use the canvas version, select **Back up and replace this local file** and confirm the sync. The previous file goes into `skill-backups` in the EvalDesk data folder. A further local edit requires a fresh confirmation. Local edits never flow back into the canvas automatically.
- **Stop sync** by clearing all destinations and confirming. To remove just one, uncheck it and click **Sync now**. Disconnecting or archiving keeps installed files. Stop syncing before changing the skill ID, which determines the folder name. Changing the display title leaves destinations intact.

Only one canvas can manage a given destination and skill ID at a time. Copies start unlinked. System, plugin, project and symbolic link paths are excluded.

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

To link steps, drag a bottom dot to another step’s top dot, or choose **Edit links**. Select a line to disconnect it. Deleting a step reconnects the surrounding steps. **Undo**, **Redo**, **Auto arrange** and **Fit workflow** are available on the canvas. Moving cards alone changes the layout. Use Command/Ctrl-S to save from the canvas or Markdown editor, Command/Ctrl-Z to undo, Shift-Command/Ctrl-Z to redo and Escape to close a panel.

## Understand the monitor

- **Paste AI result** works locally. Select **Map to steps** to inspect an existing response. **Copy skill with receipt format** adds a short request to report step statuses at the end of a reply. Paste that text and the task into your chosen chat. Return the reply to the monitor.
- With subagents off, **Start & copy instructions** creates a local listener for one workflow version. Paste the copied instructions and task into a trusted agent on this computer that can run the included loopback command. The page updates as reports arrive. A remote agent without access to your computer can use text receipts instead.
- Text reports use one line per step. Write the step number and state in double brackets. A short explanation may follow.

~~~text
[[1:done]] Read the brief.
[[2:running]]
[[3:skipped]] The user excluded this check.
[[4:failed]] The source file was unavailable.
~~~

**Done**, **Skipped**, **Failed** and **Running** describe what was reported. The agent can be mistaken. **Possible** marks a text match from a distinctive phrase, title, or optional expected output. **Unconfirmed** means the response does not establish the state. A missing report cannot establish a skipped step.

Overlapping reports and late prerequisites are shown for live runs. Reports can arrive late or out of order. Inspect the timeline before revising the skill. A live run closes when every step has a final status, when you stop it, or after 12 hours. **Recent runs** lists local reports for this exact skill version. Changes to the delegation mode, titles, instructions, prerequisites or expected outputs give a different version. Repositioning cards does not.

## Local data

The editor and its APIs stay on the loopback interface. Only **Show QR code** opens a separate read-only listener on a single private IPv4 address and a temporary port. Sharing is off at every startup. The update service contacts GitHub as described above. No model calls, external scripts, analytics, evaluation plans or background conversation scans are used. Actions such as copying instructions, exporting files and opening an explicitly selected agent link are user-controlled. Inspect the contents before sharing.

Set `EVALDESK_HOME` to choose a data folder and `EVALDESK_PORT` to use another port. The default data folders are

- macOS — `~/Library/Application Support/EvalDeskCommunity`
- Windows — `%LOCALAPPDATA%\EvalDeskCommunity`
- Linux — `$XDG_DATA_HOME/evaldesk-community` or `~/.local/share/evaldesk-community`

Saved copies use `flow-skills`, archived copies use `archived-flows` and imported files use `library`. The local database holds folders, sync destinations and last synced file digests, optional chat links, and live report history. Existing unrelated data is left in place. A linked Codex chat can be chosen from its local title index when you open the link dialog.

Pasted results stay in the current editor memory. Live reports store step titles, status changes, timestamps and any short notes from ordinary listeners. Live dispatch also stores a local snapshot of the step instructions so a run survives a restart. It clears this snapshot on completion, stop or expired-run cleanup. A token only authorizes reports and, for delegated runs, work requests for its own run. The plain skill download never includes the live token, report history, or card positions.

## Development

The canvas uses [React Flow](https://github.com/xyflow/xyflow) and [Dagre](https://github.com/dagrejs/dagre). Run the service tests from the repository root. To edit the frontend, use Node.js and pnpm in the frontend directory.

~~~sh
python3 -B -m unittest discover -s tests
cd frontend
pnpm install --frozen-lockfile
pnpm test
pnpm run build
~~~

### Publish a version

Use `packaging/VERSION` for the app version. Build the frontend after editing its source. From the repository root, `python3 -B packaging/source.py` creates the Python zip. Run `python3 packaging/build.py` with PyInstaller 6.16+ and certifi installed to build and smoke-test a native executable.

Raise the stable `X.Y.Z` version in `packaging/VERSION` and merge it into `main`. The release workflow tests all four portable builds, adds the Python download, creates `SHA256SUMS.txt` and publishes the five packages together as the latest GitHub release. Clients only see published releases. Keep asset names, the `EvalDesk/` archive root, the installation inventory, `--evaldesk-worker`, the version endpoint and exit code 42 compatible with existing launchers. Keep data changes backwards-compatible for startup recovery.

Distributed under the MIT license. See LICENSE and THIRD-PARTY-NOTICES.txt.
