# Lusor challenges

Self-contained engineering challenges that run offline in about 30 minutes. No phone, emulator, Lusor account, or API key is required.

Submissions in `challenges/submissions/` are for evaluation only and are not shipped in Lusor product code.

## Available challenges

| Challenge | Runtime | Time | Topic |
| --- | --- | --- | --- |
| [`mobile-agent-debug`](mobile-agent-debug/README.md) | Node 18+ or Python 3.9+ | 30 min | Debug four mobile-agent failures against Lusor-format UI tree snapshots |

## Fork and pull request workflow

1. Fork [`lusor-ai/lusor`](https://github.com/lusor-ai/lusor). You can optionally star or watch the repository to get updates when new challenges are added.
2. Clone your fork and create a branch for your submission.
3. Copy either starter file into `challenges/submissions/<your-github-handle>/`:

```bash
HANDLE="your-github-handle"
mkdir -p "challenges/submissions/$HANDLE"

# JavaScript (Node 18+)
cp challenges/mobile-agent-debug/starter-js/solution.mjs "challenges/submissions/$HANDLE/solution.mjs"

# Or Python (Python 3.9+)
cp challenges/mobile-agent-debug/starter-py/solution.py "challenges/submissions/$HANDLE/solution.py"
```

4. Read [`mobile-agent-debug/README.md`](mobile-agent-debug/README.md) and fix all four bugs in your copied solution file.
5. Run the local verifier until every check passes:

```bash
HANDLE="your-github-handle"

# JavaScript
node challenges/mobile-agent-debug/check.mjs "challenges/submissions/$HANDLE/solution.mjs"

# Python
python3 challenges/mobile-agent-debug/check.py "challenges/submissions/$HANDLE/solution.py"
```

6. Add `challenges/submissions/<your-github-handle>/NOTES.md` with a short summary of each bug and your fix.
7. Commit only files under `challenges/submissions/<your-github-handle>/` and open a pull request against `lusor-ai/lusor`.

See [`submissions/README.md`](submissions/README.md) for submission layout rules.

## License

Everything under `challenges/` is MIT licensed. See [`LICENSE`](LICENSE).
