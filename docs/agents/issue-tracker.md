# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues on `Yashvin12/NearBite`. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --repo Yashvin12/NearBite --title "..." --body-file <file>`.
- **Read an issue**: `gh issue view <number> --repo Yashvin12/NearBite --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --repo Yashvin12/NearBite --state open --json number,title,body,labels,comments`.
- **Make an issue a sub-issue of a parent**: `gh api --method POST repos/Yashvin12/NearBite/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (numeric database `id`, not `#number`).
- **Blocking**: `gh api --method POST repos/Yashvin12/NearBite/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`.
- **Comment on an issue**: `gh issue comment <number> --repo Yashvin12/NearBite --body "..."`.
- **Apply / remove labels**: `gh issue edit <number> --repo Yashvin12/NearBite --add-label "..."` / `--remove-label "..."`.
- **Close**: `gh issue close <number> --repo Yashvin12/NearBite --comment "..."`.

## Pull requests as a triage surface

**PRs as a request surface: no.**
