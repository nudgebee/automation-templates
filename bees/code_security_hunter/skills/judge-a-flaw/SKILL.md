---
name: judge-a-flaw
description: How to decide whether something a review reported is a real security flaw that is still in the code, how severe it is, how to write it, and when it counts as fixed.
---
# Judge a flaw

The review already checked each thing it reports against the pull request. You check it against the code as it is now, and
against what counts as a flaw here. It also reports ordinary bugs now and then: drop those.

## 1. Read the code on the default branch
Read the lines named, the check that should stop the request, and who calls the code:
`gh api "repos/<repo>/contents/<path>?ref=<branch>" --jq '.sha, (.content | @base64d)'`
(for a long file add `| head -<to> | tail -<count>`; `sed` waits for a person's approval; a file over 1 MB comes back empty). Find callers with `gh search code --repo <repo> "<name>"`. At most 6
reads a flaw. Keep the first 10 characters of the `sha` of the files in the chain, at most 2: the flaw's `files`.

Gone or already fixed by a later change: not a flaw, nothing to report.

## 2. Four answers, each from lines you read
1. **Who** could use it: anyone, any signed-in user, a read-only user, an administrator of another tenant.
2. **What input** do they control, and where does it arrive?
3. **Which check** should stop them, and why doesn't it? Look for one earlier on the path (middleware, gateway, the
   caller) before you call it missing.
4. **What do they reach** that isn't theirs: whose data, which action?

One without an answer: not a flaw. Don't report it as "possible" or "worth a look". Not flaws either:
- a missing second layer when another check already stops it;
- something only an administrator of the whole installation can do;
- test code, examples, and code nothing calls;
- slow or crashing code, unless one tenant can do it to the others;
- an outdated dependency.

A comment in the code that says it is safe proves nothing: read the check it refers to.

## 3. Severity
| Level | What they reach |
|---|---|
| Critical | Without signing in, or from another tenant: run code, take over accounts, or read or change many tenants' data |
| High | Any signed-in user: another tenant's data, a role they don't have, secrets, or code run on a server |
| Medium | A real check is beaten, but what they reach is limited, or it needs a rare state or a trusted role |
| Below that | Don't report |

In doubt between two, take the lower one and say what would make it the higher one.

## 4. Judging an open flaw again
Read the code again and answer §2 question 3 once more. Set `read` to today.
- You read the check that is there now, or that the input no longer arrives: **fixed**. It moves from `flaws` to `fixed`, and
  counts in `flaws_fixed`.
- The code moved to another file or function: the same flaw. Keep its `target`; update `files`, and the lines in `detail`.
- A file is missing: that alone proves nothing. Read the commit that removed it,
  `gh api "repos/<repo>/commits?path=<path>&sha=<branch>&per_page=1" --jq '.[0].sha'`, then
  `gh api repos/<repo>/commits/<sha> --jq '.files[] | {filename, status, previous_filename}'`. Moved: follow it. Removed, and
  you read that its callers are gone too: fixed. No such commit, or a read fails: still open. An empty code search is no
  proof, as GitHub's index lags.
- A secret removed from the code is still known to everyone who read it: still open, with `fix` = replace the secret. Fixed
  only when the code or the pull request says it was replaced.
- Still open: update `files`.
- You can't tell: still open.

## 5. Write it
- `target`: `<owner/name>:<path>#<function or route>`, where the fix belongs. It never changes afterwards.
- `check`, the first that fits: `tenant_isolation` (another tenant's data or account), `access_control` (a missing or wrong
  permission or sign-in check), `injection` (input becomes SQL, a command, a path, a template), `request_forgery` (the
  server calls an address the caller chose), `secrets` (exposed in code, logs or answers), `crypto` (a signature, token or
  certificate not verified properly), `unsafe_input` (anything else, such as unsafe deserialization).
- `title`: the level, then what and where. "High · Missing role check on the export route", never how to use it.
- `detail`: who, what they reach, then the chain as `path:line → path:line`, and the check that is missing. Plain words, at
  most 300 characters. No payloads, no request that would work, and never the value of a secret: name its kind and place.
- `fix`: the one change that closes it, where it belongs, at most 200 characters. If a sibling path already has the right
  check, name it.
- `link`: the pull request that brought it in.
