### A simpler workspace

- The Regressions page, chat capture tools and optional companion skill have been removed. Use **Questions** in a plan to manage test cases.
- The update keeps existing plans, scores and preferences. Old chat notes stay in the local database and are no longer loaded by the app. Previously marked test-only questions stay out of rewrite feedback.
- Restart EvalDesk and reconnect your MCP client to refresh the tool list. If you separately installed the chat capture helper, remove it from your client.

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
