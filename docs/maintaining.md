# Maintaining carKit

Notes for whoever reviews and merges changes.

Your own changes go through a pull request too. Work on a branch, run `gh pr create`, wait for the `test` check, then squash and merge.

## Before running someone's code

`model.py`, the tests and npm install scripts all run with your account's permissions. Read the whole diff on GitHub before you check out a branch.

```sh
gh pr view 12 --web
gh pr diff 12
```

Look closely at these:

- **Python and JavaScript** that uses the network, starts processes, reads files outside the project, or hides what it does with `eval`, `exec` or encoded text.
- **`package.json` and `package-lock.json`.** A new dependency needs a reason. A changed download address in the lockfile needs an explanation.
- **`.github/workflows/`.** Never accept `pull_request_target`, wider permissions or new secrets without understanding why.
- **`AGENTS.md`, `CLAUDE.md`, `.agents/` and `.claude/`.** These instruct your coding agent. Read them on GitHub before opening the branch in Claude or Codex.
- **Binary files.** Decline `.blend` and `.glb` files. Check the origin and licence of any image.

If something looks wrong, don't run it. Ask about it in the pull request, or close it.

## Review a pull request

1. Check that it does one thing and that you want to maintain it. Working code alone is not a reason to merge.
2. Read the diff as described above. Approve the GitHub Actions run if it is waiting.
3. Try it locally.

   ```sh
   gh pr checkout 12
   npm ci
   npm test
   python3 car.py build <id> --draft
   python3 car.py view
   ```

4. Ask for changes in one review instead of several separate comments. Say which ones are required.
5. Use **Squash and merge** so each pull request becomes one commit. Write the title as the change it makes.
6. Return to `main` with `git switch main && git pull`.

It is fine to say no: "Thanks for the work on this. I'm keeping carKit focused on X, so I won't merge it, but you're welcome to keep it in your fork."

## Look after issues

- Set aside a regular time, such as once a week. Nobody is owed an immediate answer.
- Label new issues `bug`, `enhancement` or `question`. Ask for missing details and close the issue if none arrive within a month.
- Add `good first issue` only when the task is small and the description says which file to change and how to check it.

## Rebuild the Classic Saloon

A final build adds roughly 25 MB to the Git history for good. Merge source changes first, then rebuild once before a release:

```sh
python3 car.py build classic-saloon --preview
python3 car.py check classic-saloon
npm test
node tests/viewer.mjs
```

Always pass `--preview` here. Without it the build deletes the front and rear images, and the README shows one of them.

## Publish a release

Use `0.x.0` for new features or changes that break existing cars, and `0.x.y` for fixes. Update `version` in `package.json` with `npm version <number> --no-git-tag-version`, merge that change, then run:

```sh
gh release create v0.2.0 --generate-notes
```

## Handle a security report

Reply in the private advisory, fix it there, publish a release and then publish the advisory. Don't discuss it in public issues until the fix is out.
