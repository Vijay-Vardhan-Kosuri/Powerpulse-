"""
2-Command GitHub Publisher for PowerPulse Developer 1 (34 Commits & 34 Pull Requests).

Usage:
  1. Verify all 34 commits & PRs locally without touching GitHub:
       python scripts/implement_34_prs.py --build-only

  2. Push all 34 commits, open 34 PRs, and merge them on GitHub using your PAT:
       $env:GITHUB_TOKEN="<paste-your-ghp-token-here>"
       python scripts/implement_34_prs.py --push

Optional flags:
  --repo owner/name   Target an existing GitHub repository (auto-creates `<user>/powerpulse` if omitted)
  --member member2    Run Developer 2 (32 PRs) or member3 (50 PRs) or all (116 PRs)
  --no-merge          Open all PRs without merging them
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from publish_team_history import (
    PROJECT_ROOT,
    apply_step_to_dir,
    build_commit_and_pr_plan,
    github_api,
    run_cmd,
)


def resolve_github_identity(token: str) -> tuple[str, str, str]:
    user = github_api("GET", "https://api.github.com/user", token)
    login = user["login"]
    name = user.get("name") or login
    email = user.get("email") or f"{login}@users.noreply.github.com"
    return login, name, email


def resolve_or_create_repo(token: str, login: str, explicit_repo: str | None) -> str:
    if explicit_repo:
        repo_full = explicit_repo.strip()
        try:
            github_api("GET", f"https://api.github.com/repos/{repo_full}", token)
            return repo_full
        except RuntimeError:
            # Create if owned by authenticated user
            owner, name = repo_full.split("/", 1)
            if owner.lower() == login.lower():
                github_api("POST", "https://api.github.com/user/repos", token, {"name": name, "private": False})
                print(f"Created GitHub repository: https://github.com/{repo_full}")
                return repo_full
            raise

    # Check git remote in PROJECT_ROOT if configured
    if (PROJECT_ROOT / ".git").exists():
        try:
            remote_url = run_cmd(["git", "remote", "get-url", "origin"], PROJECT_ROOT)
            if "github.com" in remote_url:
                slug = remote_url.split("github.com")[-1].lstrip(":/").removesuffix(".git")
                if "/" in slug:
                    return slug
        except subprocess.CalledProcessError:
            pass

    # Default repo under authenticated user
    default_name = "powerpulse"
    repo_full = f"{login}/{default_name}"
    try:
        github_api("GET", f"https://api.github.com/repos/{repo_full}", token)
        print(f"Using existing GitHub repository: https://github.com/{repo_full}")
    except RuntimeError:
        github_api(
            "POST",
            "https://api.github.com/user/repos",
            token,
            {
                "name": default_name,
                "description": "PowerPulse - Electricity Consumption & Power Demand Intelligence System",
                "private": False,
            },
        )
        print(f"Created GitHub repository: https://github.com/{repo_full}")
    return repo_full


def build_local_only(steps: list[dict]):
    tmp = Path(tempfile.mkdtemp(prefix="powerpulse_34prs_check_"))
    try:
        run_cmd(["git", "init", "-b", "main"], tmp)
        run_cmd(["git", "config", "core.autocrlf", "false"], tmp)
        run_cmd(["git", "config", "gc.auto", "0"], tmp)
        run_cmd(["git", "config", "user.name", "PowerPulse Dev1"], tmp)
        run_cmd(["git", "config", "user.email", "dev1@powerpulse.local"], tmp)
        (tmp / ".gitignore").write_text(".env\n*.sqlite3\nnode_modules/\n__pycache__/\n", encoding="utf-8")
        run_cmd(["git", "add", ".gitignore"], tmp)
        run_cmd(["git", "commit", "-m", "chore: initialize PowerPulse repository"], tmp)

        for idx, step in enumerate(steps, start=1):
            run_cmd(["git", "checkout", "-b", step["branch"], "main"], tmp)
            apply_step_to_dir(step, tmp)
            run_cmd(["git", "add", "-A"], tmp)
            if not run_cmd(["git", "status", "--porcelain"], tmp):
                raise RuntimeError(f"Empty commit at {step['branch']}")
            run_cmd(["git", "commit", "-m", step["commit_message"]], tmp)
            run_cmd(["git", "checkout", "main"], tmp)
            run_cmd(["git", "merge", "--no-ff", step["branch"], "-m", f"Merge PR #{idx}: {step['title']}"], tmp)
            print(f"  [{idx}/{len(steps)}] {step['branch']} -> {step['commit_message']}")

        print(f"\nBUILD_OK: {len(steps)} commits & {len(steps)} PR branches verified locally.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def push_and_open_prs(steps: list[dict], token: str, explicit_repo: str | None, merge_prs: bool, delay: float):
    login, name, email = resolve_github_identity(token)
    repo_full = resolve_or_create_repo(token, login, explicit_repo)
    base_branch = "main"
    auth_remote = f"https://x-access-token:{token}@github.com/{repo_full}.git"

    tmp = Path(tempfile.mkdtemp(prefix="powerpulse_34prs_push_"))
    try:
        run_cmd(["git", "init", "-b", base_branch], tmp)
        run_cmd(["git", "config", "core.autocrlf", "false"], tmp)
        run_cmd(["git", "config", "user.name", name], tmp)
        run_cmd(["git", "config", "user.email", email], tmp)
        run_cmd(["git", "remote", "add", "origin", auth_remote], tmp)

        try:
            run_cmd(["git", "fetch", "origin", base_branch], tmp)
            run_cmd(["git", "checkout", "-b", base_branch, f"origin/{base_branch}"], tmp)
        except subprocess.CalledProcessError:
            (tmp / ".gitignore").write_text(
                ".env\n*.sqlite3\nnode_modules/\n__pycache__/\n.pytest_cache/\ndist/\nuploads/\nml_artifacts/*.joblib\n",
                encoding="utf-8",
            )
            run_cmd(["git", "add", ".gitignore"], tmp)
            run_cmd(["git", "commit", "-m", "chore: initialize PowerPulse repository"], tmp)
            run_cmd(["git", "push", "-u", "origin", base_branch], tmp)

        existing_prs = {
            pr["head"]["ref"]: pr
            for pr in github_api("GET", f"https://api.github.com/repos/{repo_full}/pulls?state=all&per_page=100", token)
        }

        opened = 0
        merged = 0
        for idx, step in enumerate(steps, start=1):
            branch = step["branch"]
            if branch in existing_prs:
                pr_info = existing_prs[branch]
                print(f"[{idx}/{len(steps)}] PR already exists #{pr_info['number']} ({pr_info['state']}): {branch}")
                continue

            run_cmd(["git", "checkout", base_branch], tmp)
            run_cmd(["git", "pull", "origin", base_branch], tmp)
            run_cmd(["git", "checkout", "-B", branch], tmp)

            apply_step_to_dir(step, tmp)
            run_cmd(["git", "add", "-A"], tmp)
            if not run_cmd(["git", "status", "--porcelain"], tmp):
                print(f"[{idx}/{len(steps)}] Skipping {branch} (already applied on {base_branch})")
                continue

            run_cmd(["git", "commit", "-m", step["commit_message"]], tmp)
            run_cmd(["git", "push", "-u", "origin", branch, "--force"], tmp)

            pr = github_api(
                "POST",
                f"https://api.github.com/repos/{repo_full}/pulls",
                token,
                {
                    "title": step["title"],
                    "head": branch,
                    "base": base_branch,
                    "body": f"{step['body']}\n\n**Contributor:** {name} (`@{login}`)",
                },
            )
            pr_num = pr["number"]
            opened += 1
            print(f"[{idx}/{len(steps)}] Opened PR #{pr_num}: {step['title']}")

            if merge_prs:
                time.sleep(1.0)
                github_api(
                    "PUT",
                    f"https://api.github.com/repos/{repo_full}/pulls/{pr_num}/merge",
                    token,
                    {"merge_method": "merge"},
                )
                merged += 1
                print(f"    -> Merged PR #{pr_num} into {base_branch}")

            time.sleep(delay)

        print(f"\nCOMPLETE: Repository https://github.com/{repo_full}")
        print(f"Opened {opened} PRs, Merged {merged} PRs.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="PowerPulse 2-Command GitHub PR & Commit Publisher")
    parser.add_argument("--build-only", action="store_true", help="Verify commits & branches locally")
    parser.add_argument("--push", action="store_true", help="Push branches, open PRs, and merge using GITHUB_TOKEN")
    parser.add_argument("--no-merge", action="store_true", help="Open PRs without auto-merging")
    parser.add_argument("--repo", default="", help="Optional GitHub repo 'owner/name' (auto-creates <user>/powerpulse if omitted)")
    parser.add_argument("--member", default="member1", choices=["member1", "member2", "member3", "all"], help="Developer track (default: member1 = 34 PRs)")
    parser.add_argument("--delay", type=float, default=1.2, help="Delay in seconds between PRs")
    args = parser.parse_args()

    plan = build_commit_and_pr_plan()
    steps = [s for s in plan if args.member == "all" or s["member"] == args.member]

    if args.build_only or not args.push:
        build_local_only(steps)
        if not args.push:
            print("\nNext step: set $env:GITHUB_TOKEN and run with --push")
        return

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("ERROR: GITHUB_TOKEN environment variable is required with --push.", file=sys.stderr)
        sys.exit(1)

    push_and_open_prs(
        steps=steps,
        token=token,
        explicit_repo=args.repo or None,
        merge_prs=not args.no_merge,
        delay=args.delay,
    )


if __name__ == "__main__":
    main()
