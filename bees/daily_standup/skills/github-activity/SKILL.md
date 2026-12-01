---
name: github-activity
description: Reads one person's GitHub activity since a time - merged and open pull requests, reviews given, commits, assigned issues - and their stuck signals, with read-only gh search commands.
---
# GitHub activity for one person

Inputs: the person's GitHub login `L`, the time `SINCE` (UTC, `YYYY-MM-DDTHH:MM:SSZ`), its date `SINCE_DATE`
(`YYYY-MM-DD`), and the scope flags `S` built once from the `repos` setting: one `--owner X` per entry without
a `/`, one `--repo X/Y` per entry with one. Example: `repos=acme,partner/lib` gives `--owner acme --repo partner/lib`.

Use only `gh search`. Every command here is a read. Send the reads for one person in the same turn, and for
several people at once when you can.

```
gh search prs --author L --merged ">=SINCE" S --json number,title,repository,url --limit 50
gh search prs --author L --state open S --json number,title,repository,url,createdAt,updatedAt,isDraft --limit 30
gh search prs --reviewed-by L --updated ">=SINCE" S --json number,title,repository,url,author --limit 50
gh search commits --author L --committer-date ">=SINCE_DATE" S --json sha,repository,commit --limit 100
gh search issues --assignee L --state open S --json number,title,repository,url,updatedAt --limit 30
gh search prs --author L --state open --review none S --json number,title,repository,url,createdAt --limit 30
gh search prs --author L --state open --checks failure S --json number,title,repository,url --limit 30
```

Reading the answers:
- **Merged:** PRs merged since `SINCE`. Count = `prs_merged`.
- **Reviews:** drop PRs whose `author.login` is `L` (a person's own PR is not a review). Count = `reviews_given`.
- **Commits:** `--committer-date` takes a date, so drop commits whose `commit.committer.date` is before `SINCE`.
  Count the rest = `commits`. Don't list commits in the update: the PRs say the same, shorter.
- **Open PRs:** a PR updated since `SINCE` is work in progress; name it under Done ("worked on").
- **Assigned issues:** the candidates for the plan, most recently updated first, at most 3.
- **Stuck signals:**
  - an open, non-draft PR from the `--review none` read, created more than `stale_pr_days` days ago: "waiting for review N days";
  - a PR from the `--checks failure` read: "checks failing";
  - an assigned open issue whose `updatedAt` is more than `stale_issue_days` days old: "no update N days".

If a read fails (rate limit, no access), say which one in the person's update ("couldn't read reviews") and
leave that number out of `metrics`. Never guess a count, and never write 0 for a read that failed.
