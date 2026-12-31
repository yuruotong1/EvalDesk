### Shared grading rules

Write a requirement once in **Shared rules**. Reuse it across plans, categories, criteria and individual questions. Each rule lists where it is used. Edits update linked plans together while preserving the rules used for previous and ongoing evaluations.

### Question-by-question results

- See the score and counts for passed, failed, pending and review questions. Each question counts once across all rounds.
- Filter the list by status and expand a question to see its score and the reason for each round. Failed questions appear first.
- Compare the original skill with revisions during optimization. Scores stay provisional until grading and review are complete.

The score calculation is unchanged. A failed required check can still block a pass above the target score.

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
