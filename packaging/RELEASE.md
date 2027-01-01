### EvalDesk Skills

- Design workflows on the canvas. Sync a saved skill to local agents and check for conflicting edits.
- Use a separate subagent per step. The live monitor releases parallel tasks and waits for their prerequisites.
- Updates download silently in the background. When a verified version is ready, choose **Restart & update** or **Later**. Your next normal launch also installs the ready update. Keep the entire folder, including `INSTALL.json`, for in-place updates.

### Choose your download

| Computer | File ending | How to start after extraction |
| --- | --- | --- |
| Mac with Apple silicon | `macOS-arm64.zip` | Open `EvalDesk` |
| Mac with Intel processor | `macOS-x64.zip` | Open `EvalDesk` |
| Windows x64 | `Windows-x64.zip` | Open `EvalDesk.exe` |
| Linux x64 (built on Ubuntu 22.04) | `Linux-x64.tar.gz` | Run `./EvalDesk` |
| Any of these with Python 3.10+ | `Python.zip` | Run `python3 -B desk.py --open` or `py -3 -B desk.py --open` on Windows |

Save drafts and stop any previous instance before starting the new one. Use `SHA256SUMS.txt` to verify the download. Keep the terminal open while using [the local workspace](http://127.0.0.1:18767/). Press Ctrl+C to stop.

The 2.x workspace focuses on Skills. Users of 1.x can keep their evaluation workspace separately. The 1.x evaluation tools and MCP server are unavailable in Skills. Both versions keep data outside the program folder.

These portable builds have no verified publisher signature or Apple notarization. If your device blocks the app, use the Python download.
