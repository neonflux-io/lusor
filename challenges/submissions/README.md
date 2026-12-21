# Challenge submissions

Each submission lives in its own folder named after your GitHub handle:

```text
challenges/submissions/
  <github-handle>/
    solution.mjs   (or solution.py)
    NOTES.md
```

## Required files

- `solution.mjs` or `solution.py`: your passing solution for the challenge, using only the Node.js 18+ or Python 3.9+ standard library.
- `NOTES.md`: a brief explanation of the root cause and fix for each bug.

## Pull request rules

- Touch only files inside `challenges/submissions/<github-handle>/`.
- Do not add external packages, lockfiles, or binary files.
- Do not include API keys, credentials, or personal data.
- Confirm the local verifier exits with status `0` on your submission before opening the pull request.
- Submissions under this directory are for evaluation only and are not shipped in Lusor product code.
