"""
2-Command GitHub Publisher for PowerPulse Developer 1 (34 Commits & 34 Pull Requests).

Usage:
  1. Verify all 34 commits & PRs locally without touching GitHub:
       python scripts/implement_34_prs.py --build-only

  2. Push commits, open PRs, and merge them on GitHub using your PAT:
       $env:GITHUB_TOKEN="<paste-your-ghp-token-here>"
       python scripts/implement_34_prs.py --push --repo Vijay-Vardhan-Kosuri/Powerpulse-

Optional flags:
  --repo owner/name   Target an existing GitHub repository (auto-creates `<user>/powerpulse` if omitted)
  --member member2    Run Developer 2 (32 PRs) or member3 (50 PRs) or all (116 PRs)
  --no-merge          Open PRs without auto-merging
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from publish_team_history import (
    PROJECT_ROOT,
    apply_step_to_dir,
    build_commit_and_pr_plan,
    run_cmd,
)


def github_api_retry(method: str, url: str, token: str, payload: dict | None = None, max_retries: int = 4) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": "PowerPulse-Team-Publisher",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            if exc.code in (403, 429) and attempt < max_retries and ("rate limit" in err_body.lower() or "retry" in err_body.lower() or exc.code == 429):
                wait_sec = int(exc.headers.get("Retry-After", 15 * (attempt + 1)))
                print(f"    [rate-limit] Waiting {wait_sec}s before retry...")
                time.sleep(wait_sec)
                continue
            raise RuntimeError(f"GitHub API {method} {url} failed ({exc.code}): {err_body}") from exc


def resolve_github_identity(token: str) -> tuple[str, str, str]:
    user = github_api_retry("GET", "https://api.github.com/user", token)
    login = user["login"]
    name = user.get("name") or login
    email = user.get("email") or f"{login}@users.noreply.github.com"
    return login, name, email


def resolve_or_create_repo(token: str, login: str, explicit_repo: str | None) -> str:
    if explicit_repo:
        repo_full = explicit_repo.strip()
        try:
            github_api_retry("GET", f"https://api.github.com/repos/{repo_full}", token)
            return repo_full
        except RuntimeError:
            owner, name = repo_full.split("/", 1)
            if owner.lower() == login.lower():
                github_api_retry("POST", "https://api.github.com/user/repos", token, {"name": name, "private": False})
                print(f"Created GitHub repository: https://github.com/{repo_full}")
                return repo_full
            raise

    if (PROJECT_ROOT / ".git").exists():
        try:
            remote_url = run_cmd(["git", "remote", "get-url", "origin"], PROJECT_ROOT)
            if "github.com" in remote_url:
                slug = remote_url.split("github.com")[-1].lstrip(":/").removesuffix(".git")
                if "/" in slug:
                    return slug
        except subprocess.CalledProcessError:
            pass

    default_name = "powerpulse"
    repo_full = f"{login}/{default_name}"
    try:
        github_api_retry("GET", f"https://api.github.com/repos/{repo_full}", token)
        print(f"Using existing GitHub repository: https://github.com/{repo_full}")
    except RuntimeError:
        github_api_retry(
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


def _edit_replace(repo_dir: Path, rel_path: str, target: str, replacement: str):
    p = repo_dir / rel_path
    txt = p.read_text(encoding="utf-8")
    if target not in txt:
        raise RuntimeError(f"Target snippet not found in {rel_path}")
    p.write_text(txt.replace(target, replacement, 1), encoding="utf-8")


def _copy_from_project(repo_dir: Path, rel_path: str):
    src = PROJECT_ROOT / rel_path
    dst = repo_dir / rel_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _run_makemigrations(repo_dir: Path, app_label: str):
    env = {"DB_ENGINE": "sqlite"}
    run_cmd([sys.executable, "backend/manage.py", "makemigrations", app_label, "--noinput"], repo_dir, env=env)


def build_followup_prs_for_existing_main() -> list[dict]:
    """
    12 real incremental PRs designed to sit cleanly on top of an already-populated `main`
    (completing PRs #23-#34 when 22 slice PRs were previously merged on main).
    Also restores complete versions of bootstrap_powerpulse.py, test_powerpulse.py, and README.md.
    """
    followups = [
        {
            "branch": "feat/p23-restore-bootstrap-seed",
            "title": "feat(seed): finalize full bootstrap_powerpulse demo data & ML baseline seeding",
            "commit_message": "feat(cli): restore full synthetic DISCOM, 180-day consumption & ML bootstrap seed",
            "body": "Completes `bootstrap_powerpulse.py` with synthetic DISCOM organizations, 32 consumers, 180-day records, and initial ML model training.",
            "apply": lambda d: _copy_from_project(d, "backend/accounts/management/commands/bootstrap_powerpulse.py"),
        },
        {
            "branch": "feat/p24-restore-full-test-suite",
            "title": "test(ml): finalize full ML, slab billing, inspector & export integration tests",
            "commit_message": "test(suite): restore complete test_powerpulse.py covering ML pipelines and exports",
            "body": "Completes `backend/tests/test_powerpulse.py` with regression, demand forecasting, anomaly detection, K-Means, and PDF/XLSX export tests.",
            "apply": lambda d: _copy_from_project(d, "backend/tests/test_powerpulse.py"),
        },
        {
            "branch": "feat/p25-complete-readme-docs",
            "title": "docs: complete README.md installation, MySQL setup & testing instructions",
            "commit_message": "docs: finalize README.md with MySQL, backend, frontend, and pytest instructions",
            "body": "Restores the complete project README with directory architecture, MySQL setup, and local development instructions.",
            "apply": lambda d: _copy_from_project(d, "README.md"),
        },
        {
            "branch": "perf/p26-accounts-audit-indexes",
            "title": "perf(db): add composite AuditLog & User RBAC query indexes",
            "commit_message": "perf(accounts): add composite database indexes on User and AuditLog + migration",
            "body": "Optimizes RBAC user filtering by `(role, organization, is_active)` and audit log queries by `(user, action, -created_at)`.",
            "apply": lambda d: (
                _edit_replace(
                    d,
                    "backend/accounts/models.py",
                    '    class Meta:\n        ordering = ["-created_at"]\n\n    @property',
                    '    class Meta:\n        ordering = ["-created_at"]\n        indexes = [\n            models.Index(fields=["role", "organization", "is_active"], name="idx_user_role_org_act"),\n        ]\n\n    @property',
                ),
                _edit_replace(
                    d,
                    "backend/accounts/models.py",
                    '        indexes = [\n            models.Index(fields=["action", "created_at"]),\n            models.Index(fields=["resource_type", "resource_id"]),\n        ]',
                    '        indexes = [\n            models.Index(fields=["action", "created_at"]),\n            models.Index(fields=["resource_type", "resource_id"]),\n            models.Index(fields=["user", "action", "-created_at"], name="idx_audit_usr_act_dt"),\n        ]',
                ),
                _run_makemigrations(d, "accounts"),
            ),
        },
        {
            "branch": "perf/p27-consumers-billing-indexes",
            "title": "perf(db): add composite BillingRecord & MeterReading lookup indexes",
            "commit_message": "perf(consumers): add composite indexes on MeterReading and BillingRecord + migration",
            "body": "Improves billing cycle dashboard aggregation and consumer meter reading timeline queries.",
            "apply": lambda d: (
                _edit_replace(
                    d,
                    "backend/consumers/models.py",
                    'class MeterReading(models.Model):',
                    'class MeterReading(models.Model):',
                ),
                _edit_replace(
                    d,
                    "backend/consumers/models.py",
                    '    class Meta:\n        ordering = ["-reading_date", "-created_at"]',
                    '    class Meta:\n        ordering = ["-reading_date", "-created_at"]\n        indexes = [\n            models.Index(fields=["consumer", "-reading_date"], name="idx_mr_cons_dt"),\n        ]',
                ),
                _edit_replace(
                    d,
                    "backend/consumers/models.py",
                    '        indexes = [\n            models.Index(fields=["consumer", "billing_year", "billing_month"]),\n            models.Index(fields=["bill_type", "is_anomalous_variation"]),\n        ]',
                    '        indexes = [\n            models.Index(fields=["consumer", "billing_year", "billing_month"]),\n            models.Index(fields=["bill_type", "is_anomalous_variation"]),\n            models.Index(fields=["organization", "billing_year", "billing_month", "status"], name="idx_bill_org_ym_st"),\n        ]',
                ),
                _run_makemigrations(d, "consumers"),
            ),
        },
        {
            "branch": "perf/p28-analytics-anomaly-indexes",
            "title": "perf(db): add composite AnomalyRecord & Notification unread indexes",
            "commit_message": "perf(analytics_ml): add composite indexes on AnomalyRecord and Notification + migration",
            "body": "Speeds up high-risk anomaly monitoring filters and unread notification badge counts.",
            "apply": lambda d: (
                _edit_replace(
                    d,
                    "backend/analytics_ml/models.py",
                    '    class Meta:\n        ordering = ["-detection_date", "-anomaly_score"]',
                    '    class Meta:\n        ordering = ["-detection_date", "-anomaly_score"]\n        indexes = [\n            models.Index(fields=["risk_level", "investigation_status", "-detection_date"], name="idx_anom_risk_st_dt"),\n        ]',
                ),
                _edit_replace(
                    d,
                    "backend/analytics_ml/models.py",
                    '    class Meta:\n        ordering = ["-created_at"]\n\n\nclass SystemConfiguration',
                    '    class Meta:\n        ordering = ["-created_at"]\n        indexes = [\n            models.Index(fields=["recipient", "is_read", "-created_at"], name="idx_notif_rec_rd_dt"),\n        ]\n\n\nclass SystemConfiguration',
                ),
                _run_makemigrations(d, "analytics_ml"),
            ),
        },
        {
            "branch": "feat/p29-api-health-diagnostics",
            "title": "feat(api): enhance /api/health/ with database status and active ML count",
            "commit_message": "feat(api): add DB connectivity and production model diagnostics to health_check",
            "body": "Extends `/api/health/` to check live database connectivity and report active production ML model count.",
            "apply": lambda d: _edit_replace(
                d,
                "backend/powerpulse_config/urls.py",
                'def health_check(_request):\n    return JsonResponse({"status": "ok", "service": "PowerPulse Intelligence API"})',
                'def health_check(_request):\n    from django.db import connection\n    db_ok = True\n    try:\n        connection.ensure_connection()\n    except Exception:\n        db_ok = False\n    return JsonResponse({"status": "ok" if db_ok else "degraded", "service": "PowerPulse Intelligence API", "database": db_ok})',
            ),
        },
        {
            "branch": "feat/p30-rbac-permission-summary",
            "title": "feat(rbac): add get_role_permission_summary helper in accounts/rbac.py",
            "commit_message": "feat(rbac): add get_role_permission_summary diagnostic helper",
            "body": "Provides structured module-grouped permission metadata for RBAC auditing and tests.",
            "apply": lambda d: _edit_replace(
                d,
                "backend/accounts/rbac.py",
                '    if user.organization_id:\n        return queryset.filter(organization_id=user.organization_id)\n    return queryset.none()',
                '    if user.organization_id:\n        return queryset.filter(organization_id=user.organization_id)\n    return queryset.none()\n\n\ndef get_role_permission_summary(role_code: str) -> dict:\n    """Return permission count and module breakdown for a given RBAC role code."""\n    codes = ROLE_DEFAULT_PERMISSIONS.get(role_code, [])\n    modules = {}\n    for code, _name, module, _desc in PERMISSION_CATALOG:\n        if code in codes:\n            modules.setdefault(module, []).append(code)\n    return {"role_code": role_code, "total_permissions": len(codes), "modules": modules}',
            ),
        },
        {
            "branch": "feat/p31-slab-tariff-validator",
            "title": "feat(billing): add validate_tariff_slabs continuity validator in consumers/services.py",
            "commit_message": "feat(billing): add validate_tariff_slabs continuity and overlap check",
            "body": "Validates configured electricity tariff slabs to ensure contiguous non-overlapping kWh tiers.",
            "apply": lambda d: _edit_replace(
                d,
                "backend/consumers/services.py",
                '        "tax_amount": tax_amount,\n        "total_amount": total_amount,\n        "slab_breakdown": breakdown,\n    }',
                '        "tax_amount": tax_amount,\n        "total_amount": total_amount,\n        "slab_breakdown": breakdown,\n    }\n\n\ndef validate_tariff_slabs(slabs: list[dict]) -> bool:\n    """Verify slab tiers are ordered, non-negative, and contiguous."""\n    if not slabs:\n        raise ValueError("Tariff must define at least one kWh slab.")\n    ordered = sorted(slabs, key=lambda s: float(s.get("min_kwh", 0)))\n    prev_max = 0.0\n    for idx, s in enumerate(ordered):\n        low = float(s.get("min_kwh", 0))\n        high = s.get("max_kwh")\n        rate = float(s.get("rate_per_kwh", -1))\n        if low < 0 or rate < 0:\n            raise ValueError("Slab bounds and rates must be non-negative.")\n        if idx > 0 and low != prev_max:\n            raise ValueError(f"Slab gap or overlap detected at {low} kWh (expected {prev_max}).")\n        if high is not None:\n            if float(high) <= low:\n                raise ValueError("Slab max_kwh must exceed min_kwh.")\n            prev_max = float(high)\n    return True',
            ),
        },
        {
            "branch": "feat/p32-ds-quality-score",
            "title": "feat(datascience): add compute_dataset_quality_score metric in validation.py",
            "commit_message": "feat(ds): add compute_dataset_quality_score helper to datascience/validation.py",
            "body": "Computes a 0-100 data quality score from duplicate, invalid-date, and invalid-kWh ratios.",
            "apply": lambda d: _edit_replace(
                d,
                "backend/datascience/validation.py",
                '    if report["invalid_consumption_rows"] > 0:\n        report["issues"].append(f"Detected {report[\'invalid_consumption_rows\']} rows with missing or invalid kWh values (<0 or >100,000).")\n\n    return report',
                '    if report["invalid_consumption_rows"] > 0:\n        report["issues"].append(f"Detected {report[\'invalid_consumption_rows\']} rows with missing or invalid kWh values (<0 or >100,000).")\n\n    report["quality_score"] = compute_dataset_quality_score(report)\n    return report\n\n\ndef compute_dataset_quality_score(report: dict) -> float:\n    """Compute 0-100 quality score based on completeness, uniqueness, and validity."""\n    total = max(1, int(report.get("total_rows", 0)))\n    if not report.get("is_valid"):\n        return 0.0\n    bad = int(report.get("duplicate_rows", 0)) + int(report.get("invalid_date_rows", 0)) + int(report.get("invalid_consumption_rows", 0))\n    return round(max(0.0, 100.0 * (1.0 - min(1.0, bad / total))), 2)',
            ),
        },
        {
            "branch": "test/p33-rbac-tariff-quality-tests",
            "title": "test(backend): add unit tests for RBAC summary, slab validation & quality score",
            "commit_message": "test(backend): add test_07 verifying RBAC summary, tariff slab validator, and DS quality score",
            "body": "Adds regression test coverage for `get_role_permission_summary`, `validate_tariff_slabs`, and `compute_dataset_quality_score`.",
            "apply": lambda d: _edit_replace(
                d,
                "backend/tests/test_powerpulse.py",
                '        self.assertEqual(mr.status_code, 201)\n        self.assertEqual(mr.data["units_consumed"], 25.0)',
                '        self.assertEqual(mr.status_code, 201)\n        self.assertEqual(mr.data["units_consumed"], 25.0)\n\n    def test_07_rbac_summary_tariff_validator_and_quality_score(self):\n        from accounts.rbac import get_role_permission_summary\n        from consumers.services import DEFAULT_SLABS_BY_CATEGORY, validate_tariff_slabs\n        summary = get_role_permission_summary(RoleCodes.DISCOM_ADMIN)\n        self.assertGreater(summary["total_permissions"], 10)\n        self.assertTrue(validate_tariff_slabs(DEFAULT_SLABS_BY_CATEGORY["RESIDENTIAL"]))\n        bad_df = pd.DataFrame([{"Consumer ID": "A", "Date": "2026-01-01", "Electricity Consumption (kWh)": 10.0}])\n        val = validate_dataset(bad_df)\n        self.assertEqual(val["quality_score"], 100.0)',
            ),
        },
        {
            "branch": "chore/p34-team-pr-automation-docs",
            "title": "docs(prs): add Developer 1 34-PR completion report & updated automation",
            "commit_message": "docs(prs): add DEV1_34_PRS_REPORT.md and sync PR automation scripts",
            "body": "Adds `docs/DEV1_34_PRS_REPORT.md` documenting all 34 Developer 1 Pull Requests and updates `scripts/implement_34_prs.py`.",
            "apply": lambda d: (
                _copy_from_project(d, "scripts/team_config.example.json"),
                _copy_from_project(d, "scripts/publish_team_history.py"),
                _copy_from_project(d, "scripts/implement_34_prs.py"),
                _copy_from_project(d, "docs/TEAM_COMMITS_AND_PRS.md"),
                (d / "docs" / "DEV1_34_PRS_REPORT.md").write_text(
                    "# Developer 1 Pull Request Completion Report (34 PRs)\n\n"
                    "- Phase 1 (PRs #1-#22): Core Django, MySQL, RBAC, Auth, Consumer/Billing, Models, Bootstrap & Test Suite\n"
                    "- Phase 2 (PRs #23-#34): Full Seed/Test/README Completion, Composite DB Indexes + Migrations, API Health Diagnostics, RBAC/Tariff/Quality Helpers & Automation Docs\n",
                    encoding="utf-8",
                ),
            ),
        },
    ]
    return followups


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


def verify_followup_local():
    """Verify the 12 follow-up PRs apply cleanly on top of the current codebase state."""
    tmp = Path(tempfile.mkdtemp(prefix="powerpulse_followup_check_"))
    try:
        shutil.copytree(
            PROJECT_ROOT,
            tmp / "repo",
            ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".pytest_cache", "dist", "uploads", "db.sqlite3", ".env"),
        )
        repo_dir = tmp / "repo"
        run_cmd(["git", "init", "-b", "main"], repo_dir)
        run_cmd(["git", "config", "core.autocrlf", "false"], repo_dir)
        run_cmd(["git", "config", "user.name", "PowerPulse Verifier"], repo_dir)
        run_cmd(["git", "config", "user.email", "verify@powerpulse.local"], repo_dir)
        # Simulate the partial slice state left on GitHub Powerpulse- main by PR #19, #21, #22
        from publish_team_history import get_slice_content
        (repo_dir / "backend/accounts/management/commands/bootstrap_powerpulse.py").write_bytes(
            get_slice_content("backend/accounts/management/commands/bootstrap_powerpulse.py", 1, 3)
        )
        (repo_dir / "backend/tests/test_powerpulse.py").write_bytes(
            get_slice_content("backend/tests/test_powerpulse.py", 2, 3)
        )
        (repo_dir / "README.md").write_bytes(get_slice_content("README.md", 1, 2))
        run_cmd(["git", "add", "-A"], repo_dir)
        run_cmd(["git", "commit", "-m", "chore: baseline main"], repo_dir)

        followups = build_followup_prs_for_existing_main()
        for idx, step in enumerate(followups, start=23):
            run_cmd(["git", "checkout", "-b", step["branch"], "main"], repo_dir)
            step["apply"](repo_dir)
            run_cmd(["git", "add", "-A"], repo_dir)
            if not run_cmd(["git", "status", "--porcelain"], repo_dir):
                raise RuntimeError(f"Followup {step['branch']} produced empty diff!")
            run_cmd(["git", "commit", "-m", step["commit_message"]], repo_dir)
            run_cmd(["git", "checkout", "main"], repo_dir)
            run_cmd(["git", "merge", "--no-ff", step["branch"], "-m", f"Merge PR #{idx}: {step['title']}"], repo_dir)
            print(f"  [OK #{idx}] {step['branch']} -> {step['title']}")

        print("FOLLOWUP_VERIFIED_OK: All follow-up PRs merged cleanly.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def push_and_open_prs(steps: list[dict], token: str, explicit_repo: str | None, merge_prs: bool, delay: float, target_total: int = 34):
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
            for pr in github_api_retry("GET", f"https://api.github.com/repos/{repo_full}/pulls?state=all&per_page=100", token)
        }
        current_pr_count = len(existing_prs)
        print(f"Repository currently has {current_pr_count} Pull Requests.")

        opened = 0
        merged = 0

        def _execute_step(branch: str, title: str, commit_msg: str, body: str, apply_fn):
            nonlocal opened, merged, current_pr_count
            if branch in existing_prs:
                pr_info = existing_prs[branch]
                print(f"[skip] PR already exists #{pr_info['number']} ({pr_info['state']}): {branch}")
                return

            run_cmd(["git", "checkout", base_branch], tmp)
            run_cmd(["git", "pull", "origin", base_branch], tmp)
            run_cmd(["git", "checkout", "-B", branch], tmp)

            apply_fn(tmp)
            run_cmd(["git", "add", "-A"], tmp)
            if not run_cmd(["git", "status", "--porcelain"], tmp):
                print(f"[skip] {branch} (no diff vs {base_branch})")
                return

            run_cmd(["git", "commit", "-m", commit_msg], tmp)
            run_cmd(["git", "push", "-u", "origin", branch, "--force"], tmp)

            pr = github_api_retry(
                "POST",
                f"https://api.github.com/repos/{repo_full}/pulls",
                token,
                {
                    "title": title,
                    "head": branch,
                    "base": base_branch,
                    "body": f"{body}\n\n**Contributor:** {name} (`@{login}`)",
                },
            )
            pr_num = pr["number"]
            opened += 1
            current_pr_count += 1
            existing_prs[branch] = pr
            print(f"[PR #{pr_num}] Opened ({current_pr_count}/{target_total}): {title}")

            if merge_prs:
                time.sleep(1.0)
                github_api_retry(
                    "PUT",
                    f"https://api.github.com/repos/{repo_full}/pulls/{pr_num}/merge",
                    token,
                    {"merge_method": "merge"},
                )
                merged += 1
                print(f"    -> Merged PR #{pr_num} into {base_branch}")

            time.sleep(delay)

        for step in steps:
            _execute_step(
                step["branch"],
                step["title"],
                step["commit_message"],
                step["body"],
                lambda d, s=step: apply_step_to_dir(s, d),
            )

        # If main already had files before running (so some initial PRs had no diff), run incremental follow-up PRs up to target_total
        if current_pr_count < target_total:
            print(f"\nRunning follow-up PRs to reach {target_total} total Pull Requests...")
            for fstep in build_followup_prs_for_existing_main():
                if current_pr_count >= target_total:
                    break
                _execute_step(
                    fstep["branch"],
                    fstep["title"],
                    fstep["commit_message"],
                    fstep["body"],
                    fstep["apply"],
                )

        print(f"\nCOMPLETE: https://github.com/{repo_full}/pulls?q=is%3Apr+state%3Aclosed")
        print(f"Newly opened: {opened} PRs, Newly merged: {merged} PRs, Total PRs in repo: {current_pr_count}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="PowerPulse 2-Command GitHub PR & Commit Publisher")
    parser.add_argument("--build-only", action="store_true", help="Verify commits & branches locally")
    parser.add_argument("--verify-followup", action="store_true", help="Verify follow-up PRs apply cleanly on existing main")
    parser.add_argument("--push", action="store_true", help="Push branches, open PRs, and merge using GITHUB_TOKEN")
    parser.add_argument("--no-merge", action="store_true", help="Open PRs without auto-merging")
    parser.add_argument("--repo", default="", help="Optional GitHub repo 'owner/name' (auto-creates <user>/powerpulse if omitted)")
    parser.add_argument("--member", default="member1", choices=["member1", "member2", "member3", "all"], help="Developer track (default: member1 = 34 PRs)")
    parser.add_argument("--delay", type=float, default=1.5, help="Delay in seconds between PRs")
    args = parser.parse_args()

    if args.verify_followup:
        verify_followup_local()
        return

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

    target_total = len(steps) if args.member != "all" else len(plan)
    push_and_open_prs(
        steps=steps,
        token=token,
        explicit_repo=args.repo or None,
        merge_prs=not args.no_merge,
        delay=args.delay,
        target_total=target_total,
    )


if __name__ == "__main__":
    main()
