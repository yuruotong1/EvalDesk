### Turn a chat correction into a regression test

- In the original conversation, ask EvoDesk to save the fix as a regression question. Reconnect your local MCP client to discover `find_regressions` and `save_regression`. The optional helper skill is in `examples/evaldesk-regression`.
- Open **Regressions** to review the original request, corrections, test prompt and grading guide. Save another correction on the same question. Incomplete cases stay out of the plan.
- **AI Studio** can retest a private copy. The rewrite step receives general guidance and counts from eligible checks. Mark a question **Test only** to keep its feedback out of rewrites. Repeated feedback without score improvement stops the loop.
- Capture is local. EvalDesk does not scan chat history, run a model or modify the skill when saving a correction. A separately started evaluation uses the selected provider.

### Choose your download

| Computer | File ending | How to start after extraction |
| --- | --- | --- |
| Mac with Apple silicon | `macOS-arm64.zip` | Open `EvalDesk` |
| Mac with Intel processor | `macOS-x64.zip` | Open `EvalDesk` |
| Windows x64 | `Windows-x64.zip` | Open `EvalDesk.exe` |
| Linux x64 (built on Ubuntu 22.04) | `Linux-x64.tar.gz` | Run `./EvalDesk` |

The portable downloads include Python. The **Source code** archives require a separate Python installation. Use `SHA256SUMS.txt` to verify the portable files.

The launcher opens [the local workspace](http://127.0.0.1:18767/) in your browser. Keep the terminal open and press Ctrl+C to stop. Start with the included examples or connect your own model in **Models**. Model calls may incur provider charges.

These builds have no verified publisher signature or Apple notarization. If your device blocks the app, follow the source setup in the README.
