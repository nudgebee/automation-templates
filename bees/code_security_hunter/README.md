# Code Security Hunter

Reads the pull requests merged into your repositories the way a security reviewer would, and keeps one list of the flaws
still open:

1. Every 3 hours, lists what was merged into the default branch since the last run. Docs, tests, styles, lock files and
   dependency updates are left out, and the rest is ranked by risk: sign-in, permissions and tenants first, then code
   where a request reaches a database, a shell, a file or another server.
2. Has the code agent review the riskiest, 3 a run by default. It looks for the places most
   likely to be wrong, follows them to the check that should guard them, and checks each suspect on its own.
3. Reads what came back against the default branch. A flaw is listed only when it can say who could use it, with what
   input, which check is missing, and what they reach.
4. Lists each on its page with its severity, the place in the code and the fix. **Create ticket** opens the ticket.
5. Reads an open flaw's code again when its file changes, and closes it once the fix is in.

It only reads: nothing is posted on GitHub, and no pull request is opened.

## Before installing
- Link a GitHub integration that covers the repositories. It needs write access, because the code review step doesn't run
  without it, though this task agent writes nothing. Set GitHub to off
  in the task agent's access, so that no write can even be asked for.
- Choose who can see the account you install it on: **its findings describe holes that are still open**,
  and so do its runs and their conversations. There is no
  report channel for the same reason. A ticket made from a finding is as visible as the project it goes to, so don't
  send one to a public repository.
- `max_reviews` is the cost control. A review's tokens come on top of the run's own budget.

## Your own rules
Put them in `.nudgebee/review/security.md` on the default branch: where your permission checks live, what counts as a
tenant, which routes are public on purpose. It is read as it was before each change, so a pull request can't loosen the
rules for its own review. Code Review reads the same file.

## Limits in this version
- It reviews what is merged from the day it is installed (and the day before), not the code you already had.
- Busy repositories merge more than it reads: 3 reviews a run is at most 24 a day. What waited 3 days without a review is
  counted under "Not reviewed" on the dashboard.
- It doesn't find everything, and two reviews of the same change can differ. An empty list doesn't mean the code is safe.
- Pull requests from forks are counted, not reviewed.
- The list holds 10 open flaws, not counting dismissed ones. At 10 it stops reviewing until some are fixed.
- GitHub only. Outdated dependencies are the Dependency PR Reviewer's work, and image CVEs Image CVE Fix's.
