# GitHub Deep Skills Track

Use this track to learn GitHub through the Personal LMS repo instead of studying Git commands in isolation.

## 1. Why GitHub Matters For The Personal LMS

GitHub gives the Personal LMS a durable home for study workflows, reusable templates, portfolio-ready documentation, and future automation. It also gives every meaningful change a history: what changed, why it changed, who reviewed it, and whether it is ready to merge.

For certification study, that matters because the repo can become proof of process. A clean history can show how you organize labs, harden templates, document troubleshooting, and build public-safe artifacts without exposing private school data.

## 2. Git vs GitHub

Git is the local version-control tool. It tracks files, commits, branches, history, and merges on your computer.

GitHub is the hosted collaboration platform. It stores a remote copy of the repo, supports pull requests, issues, code review, project tracking, Actions, and portfolio publishing.

Short version:
- Git answers: "What changed in my local repo?"
- GitHub answers: "How do I share, review, protect, and publish those changes?"

## 3. Local Repo vs Remote Repo

The local repo is the copy on your computer. In this workspace, that is the `personal-lms-command-center` folder.

The remote repo is the GitHub-hosted copy. In this project, the remote is `origin`, which points to `FinnJack23/personal-lms-command-center`.

Common pattern:
1. Edit locally.
2. Commit locally.
3. Push to GitHub.
4. Open a pull request.
5. Review and merge into `main`.

## 4. Clone, Status, Add, Commit, Push, Pull

Core commands:
- `git clone` copies a remote repo to your machine.
- `git status` shows what branch you are on and what changed.
- `git add` stages files for the next commit.
- `git commit` records staged changes in local history.
- `git push` uploads local commits to GitHub.
- `git pull` downloads and integrates remote changes.

In the Personal LMS, use `git status --short --branch` often. It is the dashboard for branch safety.

## 5. Git Credential Manager And Authentication Basics

Git Credential Manager helps Git authenticate to GitHub without typing credentials into every command. It may use a browser login, system credential store, or existing GitHub session.

Important basics:
- Do not paste tokens into files, commits, docs, or chat logs.
- If Git cannot authenticate, do not improvise by embedding credentials in a remote URL.
- Prefer GitHub's official authentication flows, Git Credential Manager, SSH keys, or a properly scoped personal access token stored outside the repo.
- Authentication problems should not be solved by force-updating branches from stale local content.

## 6. Branches And Why Codex Uses Isolated Branches

A branch is a movable pointer to a line of work. `main` should stay stable. Feature branches hold focused changes until they are reviewed.

Codex uses isolated branches because it keeps agent work separate from human setup, current production docs, and other PRs. Good Codex branch names describe the task:
- `codex/setup-foundation`
- `codex/template-hardening-clean`
- `codex/github-deep-skills-track`

Rule: do not edit `main` directly for feature work.

## 7. Pull Requests And Code Review

A pull request asks to merge one branch into another. In this repo, feature branches normally target `main`.

A good PR includes:
- A focused title.
- A short summary of why the change exists.
- A list of important files changed.
- Notes about validation.
- A clear statement when no scripts, credentials, or private data were added.

Code review is the pause between "I wrote it" and "it belongs in main."

## 8. Squash Merge vs Merge Commit vs Rebase

Squash merge combines all commits from a PR into one commit on `main`. This keeps history simple and is useful for focused PRs like foundation setup.

Merge commit preserves the branch's full commit history and adds a merge commit. This is useful when the branch history itself is meaningful.

Rebase replays commits onto a newer base. This keeps a branch current with `main` and can simplify the final PR diff.

Practical rule:
- Use squash merge for clean milestone PRs.
- Use rebase to update feature branches before review.
- Avoid rewriting shared branches unless everyone understands the plan.

## 9. What Happened In The PR #1 / PR #3 Workflow

PR #1 created the foundation branch and was squash-merged into `main`. That made `main` contain one clean foundation commit instead of every intermediate setup commit.

The template-hardening work had started before PR #1 was merged. After PR #1 merged, the hardening branch needed to be based on the new `main` so it did not accidentally overwrite or omit foundation files.

The safer recovery was:
1. Start from latest `origin/main`.
2. Create `codex/template-hardening-clean`.
3. Layer only the intended hardening files on top.
4. Preserve all foundation files already in `main`.
5. Open PR #3 from the clean branch.

The lesson: when branch history gets messy, rebuild the branch from the correct base and apply only the intended change set.

## 10. How To Recover From A Diverged Branch

A branch is diverged when local and remote both have commits the other side does not have.

Safe recovery steps:
1. Stop and run `git status --short --branch`.
2. Identify the base branch, usually `main`.
3. Fetch or pull the latest base branch.
4. Decide whether to rebase, merge, or rebuild a clean branch.
5. Preserve work by checking diffs before rewriting history.

If the branch contains work that should survive, do not delete it blindly. Create a clean branch from `origin/main` and copy only the intended files or commits.

## 11. Safe Force Push With `--force-with-lease`

Sometimes a rebased branch must replace the remote branch. Use:

```powershell
git push --force-with-lease origin codex/example-branch
```

`--force-with-lease` is safer than `--force` because it refuses to overwrite remote work that appeared after your last fetch.

Use it only when:
- You intentionally rebased or rewrote your feature branch.
- You are not targeting `main`.
- You verified the diff against `origin/main`.
- You know no one else pushed new work to that branch.

## 12. Why Not To Overwrite A Branch Tree From Stale Content

A full-tree update replaces the branch with a complete file tree. If that tree was created from stale local content, it can silently drop files that were added to `main` later.

This repo hit that risk after PR #1 merged. A stale hardening branch did not include every foundation file from the merged PR. Updating the branch from that stale tree could have removed files like `obsidian/README.md` or `resources/source-links.md` from the PR comparison.

Safer rule:
- Start from latest `origin/main`.
- Apply only the intended file changes.
- Confirm preserved files still exist.
- Compare branch to `main` before opening the PR.

## 13. Markdown For Technical Documentation

Markdown is the main documentation format for the Personal LMS.

Use:
- `#` for page title.
- `##` for major sections.
- Bullets for short checklists.
- Tables for structured lab data.
- Fenced code blocks for paste-ready commands.
- Relative links for files in the repo.

Good Markdown is readable in GitHub, plain text, and future PDF exports.

## 14. Repo Hygiene And `.gitignore`

Repo hygiene means keeping the repo useful, safe, and easy to review.

Good hygiene:
- Commit templates, docs, redacted examples, and scripts.
- Keep private source files outside GitHub.
- Use `.gitignore` for generated files, private exports, local environment files, and Packet Tracer files that may contain credentials.
- Run `git status --short` before committing.

Never rely on `.gitignore` alone for security. If a secret was committed, it needs cleanup and credential rotation.

## 15. Issues, Labels, Milestones, And Projects

Issues track work items, bugs, tasks, or questions.

Labels classify issues, such as `docs`, `automation`, `template`, or `security`.

Milestones group issues toward a larger goal, such as "Template Hardening" or "Automation v1".

Projects organize issues and PRs into a board or roadmap. For this repo, a project could track foundation, template hardening, automation scripts, portfolio work, and dashboard work.

## 16. GitHub Actions Overview

GitHub Actions runs automated workflows on GitHub.

Possible future uses for this repo:
- Check Markdown links.
- Lint Markdown style.
- Export Markdown to PDF.
- Validate Quizlet CSV headers.
- Run tests for future scripts.

Do not add Actions until there is a clear validation need and the workflow does not expose private files.

## 17. Security Basics

Key terms:
- Secret: any sensitive value that should not appear in Git.
- Token: a credential used by a tool or API.
- SSH key: a key pair used for authentication.
- PAT: personal access token.
- Private repo: access is limited.
- Public repo: visible to the public.

Rules for this repo:
- Do not commit school passwords, tokens, SSH keys, browser cookies, student IDs, grades, or private screenshots.
- Use GitHub secrets for automation credentials only when needed.
- Store private source documents outside the repo.
- Assume portfolio-ready content may eventually become public.

## 18. Portfolio Publishing Workflow

A good portfolio workflow separates private raw work from public-safe summaries.

Suggested flow:
1. Complete the lab or study task privately.
2. Create a redacted closeout in Markdown.
3. Remove private source names, screenshots, credentials, exact question text, grades, and restricted details.
4. Link the redacted summary from `portfolio/`.
5. Open a PR for review before publishing.

Portfolio artifacts should show skills, process, troubleshooting, and reflection without exposing restricted content.

## 19. Codex + GitHub Workflow

Use Codex for repo work that benefits from repeatable edits:
- Creating templates.
- Hardening docs.
- Building future scripts.
- Opening PRs.
- Updating branch structure.
- Debugging Git/GitHub workflows.

Good Codex workflow:
1. Start from `main`.
2. Create a `codex/...` branch.
3. Make small commits.
4. Push the branch.
5. Open a PR.
6. Review before merge.

Codex should not merge PRs unless explicitly asked.

## 20. Weekly Practice Plan Using This Repo

Week 1:
- Practice `status`, `branch`, `add`, `commit`, and `log`.
- Edit a Markdown note and open a small PR.

Week 2:
- Create a feature branch from `main`.
- Rebase it after `main` changes.
- Resolve a simple Markdown conflict.

Week 3:
- Create issues for automation tasks.
- Add labels and organize next work.
- Draft a project board structure.

Week 4:
- Add a Markdown link-check workflow plan.
- Practice reviewing a PR.
- Squash-merge a completed docs PR only after review.

Ongoing:
- Keep private study material out of GitHub.
- Use branches for every meaningful change.
- Treat every PR as portfolio practice.
