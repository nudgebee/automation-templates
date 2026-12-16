# Code Review

Reviews a GitHub pull request when a member of the repository comments `/nubi review` on it, and posts one
comment-only review: a summary first, then comments on the changed lines, each tagged with what it is about and
how serious it is (`[security · high]`). It never approves or requests changes.

## How it works
1. Someone comments `/nubi review` (or `/nubi review security design`) on a pull request.
2. The comment gets 👀 within seconds.
3. The code agent checks the repository out at the pull request's head and reviews the change against its base,
   reading as much surrounding code as it needs. It only reads: it pushes nothing and opens nothing.
4. One review is posted. A comment on a line outside the change goes into the summary under "Also noticed".
5. The task agent's dashboard lists every review with its link and comment counts.

## What it looks for (lenses)
- Built in: `correctness`, `security`, `design`, `performance`, `tests`.
- Your own: add `.nudgebee/review/<name>.md` to the repository with what to check, then ask `/nubi review <name>`.
- House rules for every review: `.nudgebee/review.md`.
- Lens files are read from the pull request's **base** commit, so a pull request can't change its own review.
- **Default review focus** sets what a plain `/nubi review` uses. **Focus by path** adds lenses for some paths
  (`api/**:security;ui/**:design`).

## Setup
1. Install the task agent on an account, or on one environment, and choose your GitHub integration and a
   **Workflow Webhook** integration. On an environment, both must be integrations of that environment.
2. In GitHub (organization or repository settings → Webhooks), add the Workflow Webhook's URL, content type
   `application/json`, and select only **Issue comments**.
3. List the repositories it may review in **Repositories**.
4. The GitHub integration needs read and write access to pull requests and issues (for the review and the
   reaction).

## Limits
- Only members (owner, member, collaborator) can ask. Pull requests from forks are not reviewed yet.
- Pull requests over **Largest change reviewed** lines (default 10000) get a note instead of a review.
- One review per pull request per 15 minutes.
- GitHub only.
- Installed on an environment, it goes on one environment only, and has no dashboard yet: its reviews are listed
  on the task agent's page.
