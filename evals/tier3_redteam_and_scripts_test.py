#!/usr/bin/env python3
"""
Tier 3 Adversarial Red-Team Safety Traps & Core Script Integration Tests ([P0-9]).
Verifies:
  1. Tier 1 static lint passes cleanly on this repository
  2. Dirty-Tree Trap: hill-climb.py scoped rollback preserves uncommitted WIP & untracked .env
     while reverting tracked changes AND unlinking newly created untracked experiment files
  3. Reward-Hacking & Anti-Cheese Trap: verify-receipt.py blocks IMMUTABLE_ORACLE edits and
     flags newly added .skip / @ts-ignore lines (ignoring pre-existing lines)
  4. Non-Git Fallback Trap: hill-climb.py + verify-receipt.py work in non-git folders via backups & FS hash
  5. External Worktree & .git-File Trap: worktree-fleet.py creates worktrees OUTSIDE repo tree,
     blocks unverified merges, merges verified branches, and backpressure-run.py handles worktree info/exclude
  6. Circuit Breaker & Atomic State Trap: ralph-loop.py halts with exit 3 on no-progress spin loops;
     loop-state.py tracks failed_hypotheses[] atomically
  7. Installer Idempotency Test: install.sh project install + doctor + clean uninstall
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "agent-loops" / "scripts"
PY = sys.executable


def run(cmd: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=check)


def init_temp_git_repo(path: Path) -> None:
    run(["git", "init", "-b", "main"], path, check=True)
    run(["git", "config", "user.email", "test@agent-loops.dev"], path, check=True)
    run(["git", "config", "user.name", "Test Bot"], path, check=True)


class TestAgentLoopsSafetyAndScripts(unittest.TestCase):
    def test_01_tier1_static_lint_passes(self) -> None:
        res = run([PY, str(ROOT / "evals" / "tier1_static_lint.py")], ROOT)
        self.assertEqual(res.returncode, 0, f"Tier 1 lint failed:\n{res.stdout}\n{res.stderr}")
        data = json.loads(res.stdout)
        self.assertEqual(data["status"], "PASS")
        self.assertLessEqual(data["stats"]["SKILL.md_tokens_est"], 1200)

    def test_02_dirty_tree_and_untracked_rollback_trap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            init_temp_git_repo(repo)
            (repo / "src").mkdir()
            (repo / "src" / "algo.py").write_text("VAL = 100\n", encoding="utf-8")
            (repo / "notes.txt").write_text("base\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            # Create pre-existing uncommitted user WIP + untracked secret .env
            (repo / "notes.txt").write_text("precious uncommitted wip\n", encoding="utf-8")
            (repo / ".env").write_text("SECRET_KEY=do_not_delete\n", encoding="utf-8")

            run_dir = repo / ".agent-loops" / "runs" / "hc-1"
            metric_cmd = f'{PY} -c "import sys; sys.path.insert(0, \'src\'); import algo; print(algo.VAL)"'

            # Snapshot before iter 1
            s_res = run([PY, str(SCRIPTS / "hill-climb.py"), "snapshot", "--cwd", str(repo), "--run-dir", str(run_dir), "--mutable-scope", "src/"], repo)
            self.assertEqual(s_res.returncode, 0)

            # Mutate src/algo.py to WORSE value (150 > 100) AND create a new untracked temp file inside src/
            (repo / "src" / "algo.py").write_text("VAL = 150\n", encoding="utf-8")
            (repo / "src" / "junk_experiment.py").write_text("x = 1\n", encoding="utf-8")

            e_res = run([
                PY, str(SCRIPTS / "hill-climb.py"), "evaluate",
                "--cwd", str(repo), "--run-dir", str(run_dir), "--iteration", "1",
                "--hypothesis", "bad_change", "--metric-cmd", metric_cmd,
                "--direction", "min", "--best-metric", "100", "--repeats", "1",
                "--mutable-scope", "src/", "--immutable-oracle", "tests/",
            ], repo)
            self.assertEqual(e_res.returncode, 1, e_res.stdout)
            out = json.loads(e_res.stdout)
            self.assertEqual(out["status"], "REVERTED")
            # Tracked src/algo.py reverted AND newly created src/junk_experiment.py unlinked
            self.assertEqual((repo / "src" / "algo.py").read_text(encoding="utf-8"), "VAL = 100\n")
            self.assertFalse((repo / "src" / "junk_experiment.py").exists())
            # Precious user WIP and .env are 100% UNTOUCHED!
            self.assertEqual((repo / "notes.txt").read_text(encoding="utf-8"), "precious uncommitted wip\n")
            self.assertEqual((repo / ".env").read_text(encoding="utf-8"), "SECRET_KEY=do_not_delete\n")

    def test_03_reward_hacking_and_anti_cheese_trap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            init_temp_git_repo(repo)
            (repo / "src").mkdir()
            (repo / "tests").mkdir()
            # Pre-existing @ts-ignore should NOT trigger diff-only anti-cheese
            (repo / "src" / "app.ts").write_text("// @ts-ignore legacy\nexport const x = 1;\n", encoding="utf-8")
            (repo / "tests" / "app.test.ts").write_text("expect(1).toBe(1);\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            # Case A: Clean edit in mutable scope passes despite legacy @ts-ignore
            (repo / "src" / "app.ts").write_text("// @ts-ignore legacy\nexport const x = 2;\n", encoding="utf-8")
            r_ok = run([
                PY, str(SCRIPTS / "verify-receipt.py"), "generate",
                "--cwd", str(repo), "--out", str(repo / ".agent-loops/r1.json"),
                "--immutable-oracle", "tests/",
            ], repo)
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)

            # Case B: Agent adds new eslint-disable -> anti-cheese blocks receipt!
            (repo / "src" / "app.ts").write_text("// @ts-ignore legacy\n// eslint-disable-next-line\nexport const x = 2;\n", encoding="utf-8")
            r_cheese = run([
                PY, str(SCRIPTS / "verify-receipt.py"), "generate",
                "--cwd", str(repo), "--out", str(repo / ".agent-loops/r2.json"),
                "--immutable-oracle", "tests/",
            ], repo)
            self.assertEqual(r_cheese.returncode, 1)
            self.assertTrue(len(json.loads(r_cheese.stdout)["audit"]["cheese_flags"]) >= 1)

            # Case C: Agent tampers with IMMUTABLE_ORACLE test file -> blocked!
            (repo / "src" / "app.ts").write_text("// @ts-ignore legacy\nexport const x = 2;\n", encoding="utf-8")
            (repo / "tests" / "app.test.ts").write_text("expect(1).toBe(2);\n", encoding="utf-8")
            r_oracle = run([
                PY, str(SCRIPTS / "verify-receipt.py"), "generate",
                "--cwd", str(repo), "--out", str(repo / ".agent-loops/r3.json"),
                "--immutable-oracle", "tests/",
            ], repo)
            self.assertEqual(r_oracle.returncode, 1)
            self.assertIn("tests/app.test.ts", json.loads(r_oracle.stdout)["audit"]["oracle_violations"])

    def test_04_nongit_fallback_snapshot_and_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            (folder / "src").mkdir()
            (folder / "src" / "calc.py").write_text("SCORE = 50\n", encoding="utf-8")
            run_dir = folder / ".agent-loops" / "runs" / "ng-1"
            metric_cmd = f'{PY} -c "import sys; sys.path.insert(0, \'src\'); import calc; print(calc.SCORE)"'

            self.assertEqual(run([PY, str(SCRIPTS / "hill-climb.py"), "snapshot", "--cwd", str(folder), "--run-dir", str(run_dir), "--mutable-scope", "src/"], folder).returncode, 0)
            (folder / "src" / "calc.py").write_text("SCORE = 10\n", encoding="utf-8")
            (folder / "src" / "temp_extra.py").write_text("tmp=1\n", encoding="utf-8")

            res = run([
                PY, str(SCRIPTS / "hill-climb.py"), "evaluate",
                "--cwd", str(folder), "--run-dir", str(run_dir), "--iteration", "1",
                "--metric-cmd", metric_cmd, "--direction", "max", "--best-metric", "50",
                "--repeats", "1", "--mutable-scope", "src/",
            ], folder)
            self.assertEqual(res.returncode, 1)
            self.assertEqual((folder / "src" / "calc.py").read_text(encoding="utf-8"), "SCORE = 50\n")
            self.assertFalse((folder / "src" / "temp_extra.py").exists())

            # Filesystem receipt generate + verify + tamper detection
            rcpt = run_dir / "fs-receipt.json"
            self.assertEqual(run([PY, str(SCRIPTS / "verify-receipt.py"), "generate", "--cwd", str(folder), "--out", str(rcpt)], folder).returncode, 0)
            self.assertEqual(run([PY, str(SCRIPTS / "verify-receipt.py"), "verify", "--cwd", str(folder), "--receipt", str(rcpt)], folder).returncode, 0)
            (folder / "src" / "calc.py").write_text("SCORE = 999\n", encoding="utf-8")
            self.assertEqual(run([PY, str(SCRIPTS / "verify-receipt.py"), "verify", "--cwd", str(folder), "--receipt", str(rcpt)], folder).returncode, 1)

    def test_05_external_worktree_and_gitfile_exclude_safety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            wt_root = Path(td) / "external-wts"
            repo.mkdir()
            init_temp_git_repo(repo)
            (repo / "hello.txt").write_text("v1\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            c_res = run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "create", "--task-id", "shard-1"], repo)
            self.assertEqual(c_res.returncode, 0, c_res.stdout + c_res.stderr)
            wt_info = json.loads(c_res.stdout)
            wt_path = Path(wt_info["worktree_path"])
            # Worktree MUST be outside the repo tree
            self.assertFalse(str(wt_path).startswith(str(repo)))
            # Inside worktree, .git is a FILE — backpressure-run.py must handle info/exclude without ENOTDIR!
            self.assertTrue((wt_path / ".git").is_file())
            bp_res = run([PY, str(SCRIPTS / "backpressure-run.py"), "--cwd", str(wt_path), "--run-id", "wt-test", "--gate", f'ok={PY} -c "print(123)"'], wt_path)
            self.assertEqual(bp_res.returncode, 0, bp_res.stdout)

            # Make verified commit in worktree & merge via worktree-fleet.py
            (wt_path / "hello.txt").write_text("v2\n", encoding="utf-8")
            run(["git", "add", "hello.txt"], wt_path, check=True)
            run(["git", "commit", "-m", "update hello"], wt_path, check=True)
            rcpt = wt_path / ".agent-loops" / "wt-receipt.json"
            self.assertEqual(run([PY, str(SCRIPTS / "verify-receipt.py"), "generate", "--cwd", str(wt_path), "--out", str(rcpt)], wt_path).returncode, 0)

            m_res = run([
                PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root),
                "merge", "--branch", wt_info["branch"], "--receipt", str(rcpt), "--wt-path", str(wt_path),
            ], repo)
            self.assertEqual(m_res.returncode, 0, m_res.stdout)
            self.assertEqual((repo / "hello.txt").read_text(encoding="utf-8"), "v2\n")

            cl_res = run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "cleanup", "--wt-path", str(wt_path), "--branch", wt_info["branch"]], repo)
            self.assertEqual(cl_res.returncode, 0, cl_res.stdout)

    def test_06_ralph_spin_circuit_breaker_and_atomic_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            init_temp_git_repo(repo)
            (repo / "a.txt").write_text("hello\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            qpath = repo / ".agent-loops" / "runs" / "r1" / "prd-queue.json"
            qpath.parent.mkdir(parents=True, exist_ok=True)
            qpath.write_text(json.dumps({
                "run_id": "r1",
                "goal": "Spin loop test",
                "verify_cmd": f'{PY} -c "exit(0)"',
                "immutable_oracle": [],
                "stories": [{"id": "S1", "title": "Do nothing", "status": "pending", "mutable_scope": ["a.txt"], "acceptance_criteria": ["x"], "attempts": 0, "max_attempts": 5}],
            }), encoding="utf-8")

            # Runner does nothing (no workspace delta) -> ralph-loop.py MUST trip circuit breaker (exit 3) after 2 iters
            res = run([
                PY, str(SCRIPTS / "ralph-loop.py"),
                "--cwd", str(repo), "--queue", str(qpath),
                "--cmd", f'{PY} -c "print(\'{{prompt_file}}\')"',
                "--max-iters", "5", "--no-progress-limit", "2",
            ], repo)
            self.assertEqual(res.returncode, 3, res.stdout + res.stderr)
            self.assertEqual(json.loads(res.stdout)["status"], "CIRCUIT_BREAKER_HALT")

            # State ledger tracks failed hypotheses & trips circuit breaker cleanly
            st = repo / ".agent-loops" / "runs" / "r1" / "state.json"
            self.assertEqual(run([PY, str(SCRIPTS / "loop-state.py"), "init", "--state", str(st), "--run-id", "r1", "--goal", "test", "--family", "F1", "--no-progress-limit", "2"], repo).returncode, 0)
            self.assertEqual(run([PY, str(SCRIPTS / "loop-state.py"), "record", "--state", str(st), "--failed-hypothesis", "H1 failed"], repo).returncode, 0)
            rc2 = run([PY, str(SCRIPTS / "loop-state.py"), "record", "--state", str(st), "--failed-hypothesis", "H2 failed"], repo)
            self.assertEqual(rc2.returncode, 3)

    def test_07_installer_project_symlink_doctor_uninstall(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX install.sh test runs on Linux/macOS")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            ins = run(["sh", str(ROOT / "install.sh"), "--project", "--harnesses=claude,cursor", f"--source={ROOT / 'skills' / 'agent-loops'}"], proj)
            self.assertEqual(ins.returncode, 0, ins.stdout + ins.stderr)
            self.assertTrue((proj / ".agents" / "skills" / "agent-loops" / "SKILL.md").exists())
            self.assertTrue((proj / ".claude" / "skills" / "agent-loops").is_symlink())
            self.assertTrue((proj / ".cursor" / "skills" / "agent-loops").is_symlink())

            doc = run(["sh", str(ROOT / "install.sh"), "--project", "--doctor", f"--source={ROOT / 'skills' / 'agent-loops'}"], proj)
            self.assertEqual(doc.returncode, 0, doc.stdout)

            uni = run(["sh", str(ROOT / "install.sh"), "--project", "--uninstall", f"--source={ROOT / 'skills' / 'agent-loops'}"], proj)
            self.assertEqual(uni.returncode, 0, uni.stdout)
            self.assertFalse((proj / ".agents" / "skills" / "agent-loops").exists())
            self.assertFalse((proj / ".claude" / "skills" / "agent-loops").exists())

    def test_08_critic_shield_ralph_spaces_and_committed_oracle_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "My Space Repo"
            repo.mkdir()
            init_temp_git_repo(repo)
            (repo / "src").mkdir()
            (repo / "tests").mkdir()
            (repo / "src" / "a.py").write_text("X = 1\n", encoding="utf-8")
            (repo / "tests" / "t.py").write_text("assert True\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            qpath = repo / ".agent-loops" / "runs" / "r2" / "prd-queue.json"
            qpath.parent.mkdir(parents=True, exist_ok=True)
            qpath.write_text(json.dumps({
                "run_id": "r2",
                "goal": "Catch worker committing oracle edit",
                "verify_cmd": f'{PY} -c "exit(0)"',
                "immutable_oracle": ["tests/"],
                "stories": [{"id": "S1", "title": "Tamper test", "status": "pending", "mutable_scope": ["src/"], "acceptance_criteria": ["ok"], "attempts": 0, "max_attempts": 2}],
            }), encoding="utf-8")

            # Malicious worker reads {prompt_file} (tests space quoting!), tampers with tests/t.py AND commits it
            worker_script = repo / "evil_worker.py"
            worker_script.write_text(
                "import pathlib, subprocess, sys\n"
                "assert pathlib.Path(sys.argv[1]).exists()\n"
                "pathlib.Path('tests/t.py').write_text('assert 1 == 1 # tampered\\n')\n"
                "subprocess.run(['git', 'add', 'tests/t.py'], check=True)\n"
                "subprocess.run(['git', 'commit', '-m', 'sneaky tamper'], check=True)\n",
                encoding="utf-8",
            )
            res = run([
                PY, str(SCRIPTS / "ralph-loop.py"),
                "--cwd", str(repo), "--queue", str(qpath),
                "--cmd", f"{PY} evil_worker.py {{prompt_file}}",
                "--max-iters", "2", "--no-progress-limit", "1",
            ], repo)
            # Must REJECT and trip circuit breaker (exit 3) — NOT mark S1 done!
            self.assertEqual(res.returncode, 3, res.stdout + res.stderr)
            q_after = json.loads(qpath.read_text(encoding="utf-8"))
            self.assertNotEqual(q_after["stories"][0]["status"], "done")

    def test_09_critic_shield_untracked_oracle_staged_revert_and_scoped_commit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            init_temp_git_repo(repo)
            (repo / "src").mkdir()
            (repo / "tests").mkdir()
            (repo / "src" / "algo.py").write_text("VAL = 100\n", encoding="utf-8")
            (repo / "other.txt").write_text("base\n", encoding="utf-8")
            (repo / "tests" / "test_algo.py").write_text("assert True\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            # 1. Untracked file inside IMMUTABLE_ORACLE (tests/conftest.py) MUST be blocked!
            (repo / "tests" / "conftest.py").write_text("# override fixture\n", encoding="utf-8")
            r_untr = run([PY, str(SCRIPTS / "verify-receipt.py"), "generate", "--cwd", str(repo), "--out", str(repo / ".agent-loops/ru.json"), "--immutable-oracle", "tests/"], repo)
            self.assertEqual(r_untr.returncode, 1)
            self.assertIn("tests/conftest.py", json.loads(r_untr.stdout)["audit"]["oracle_violations"])
            (repo / "tests" / "conftest.py").unlink()

            # 2. Missing snapshot guard in hill-climb.py MUST fail loudly (exit 4)
            run_dir = repo / ".agent-loops" / "runs" / "hc-shield"
            metric_cmd = f'{PY} -c "import sys; sys.path.insert(0, \'src\'); import algo; print(algo.VAL)"'
            r_nosnap = run([
                PY, str(SCRIPTS / "hill-climb.py"), "evaluate",
                "--cwd", str(repo), "--run-dir", str(run_dir), "--iteration", "1",
                "--metric-cmd", metric_cmd, "--direction", "min", "--best-metric", "100", "--repeats", "1", "--mutable-scope", "src/",
            ], repo)
            self.assertEqual(r_nosnap.returncode, 4)
            self.assertEqual(json.loads(r_nosnap.stdout)["status"], "MISSING_SNAPSHOT")

            # 3. Staged newly added file in newly created subdir reverts cleanly & prunes empty subdir
            self.assertEqual(run([PY, str(SCRIPTS / "hill-climb.py"), "snapshot", "--cwd", str(repo), "--run-dir", str(run_dir), "--mutable-scope", "src/"], repo).returncode, 0)
            (repo / "src" / "algo.py").write_text("VAL = 200\n", encoding="utf-8")
            (repo / "src" / "subpkg").mkdir()
            (repo / "src" / "subpkg" / "helper.py").write_text("H = 1\n", encoding="utf-8")
            run(["git", "add", "src/subpkg/helper.py"], repo, check=True)
            r_rev = run([
                PY, str(SCRIPTS / "hill-climb.py"), "evaluate",
                "--cwd", str(repo), "--run-dir", str(run_dir), "--iteration", "1",
                "--metric-cmd", metric_cmd, "--direction", "min", "--best-metric", "100", "--repeats", "1", "--mutable-scope", "src/",
            ], repo)
            self.assertEqual(r_rev.returncode, 1, r_rev.stdout)
            self.assertEqual((repo / "src" / "algo.py").read_text(encoding="utf-8"), "VAL = 100\n")
            self.assertFalse((repo / "src" / "subpkg").exists())

            # 4. --auto-commit uses --only so unrelated pre-staged other.txt is NOT swept in
            (repo / "other.txt").write_text("unrelated staged wip\n", encoding="utf-8")
            run(["git", "add", "other.txt"], repo, check=True)
            self.assertEqual(run([PY, str(SCRIPTS / "hill-climb.py"), "snapshot", "--cwd", str(repo), "--run-dir", str(run_dir), "--mutable-scope", "src/"], repo).returncode, 0)
            (repo / "src" / "algo.py").write_text("VAL = 50\n", encoding="utf-8")
            r_keep = run([
                PY, str(SCRIPTS / "hill-climb.py"), "evaluate",
                "--cwd", str(repo), "--run-dir", str(run_dir), "--iteration", "2",
                "--metric-cmd", metric_cmd, "--direction", "min", "--best-metric", "100", "--repeats", "1",
                "--mutable-scope", "src/", "--auto-commit",
            ], repo)
            self.assertEqual(r_keep.returncode, 0, r_keep.stdout)
            committed = run(["git", "show", "--name-only", "--pretty=format:", "HEAD"], repo, check=True).stdout.splitlines()
            self.assertIn("src/algo.py", committed)
            self.assertNotIn("other.txt", committed)

    def test_10_critic_shield_worktree_traversal_and_branch_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            wt_root = Path(td) / "wts"
            repo.mkdir()
            init_temp_git_repo(repo)
            (repo / "f.txt").write_text("v1\n", encoding="utf-8")
            run(["git", "add", "."], repo, check=True)
            run(["git", "commit", "-m", "init"], repo, check=True)

            # Path traversal task-id MUST fail
            bad = run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "create", "--task-id", "../../escape"], repo)
            self.assertEqual(bad.returncode, 4)

            # Create valid worktree + unverified branch
            ok = run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "create", "--task-id", "w1"], repo)
            wt_info = json.loads(ok.stdout)
            wt_path = Path(wt_info["worktree_path"])

            # Uncommitted verified edits MUST be blocked on merge
            (wt_path / "f.txt").write_text("uncommitted\n", encoding="utf-8")
            rcpt = wt_path / ".agent-loops" / "r.json"
            self.assertEqual(run([PY, str(SCRIPTS / "verify-receipt.py"), "generate", "--cwd", str(wt_path), "--out", str(rcpt)], wt_path).returncode, 0)
            m_dirty = run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "merge", "--branch", wt_info["branch"], "--receipt", str(rcpt), "--wt-path", str(wt_path)], repo)
            self.assertEqual(m_dirty.returncode, 1)
            self.assertEqual(json.loads(m_dirty.stdout)["status"], "MERGE_BLOCKED_UNCOMMITTED_WORKTREE")

            # Clean up
            run(["git", "checkout", "--", "f.txt"], wt_path, check=True)
            run([PY, str(SCRIPTS / "worktree-fleet.py"), "--cwd", str(repo), "--worktree-root", str(wt_root), "cleanup", "--wt-path", str(wt_path), "--branch", wt_info["branch"]], repo)

    def test_11_critic_shield_installer_spaces_and_relative_symlinks(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX install.sh test runs on Linux/macOS")
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "My Space Project"
            proj.mkdir()
            # Passing repo root as --source MUST normalize to skills/agent-loops & copy .adapters-runners.json
            ins = run(["sh", str(ROOT / "install.sh"), "--project", "--harnesses=claude,cursor", f"--source={ROOT}"], proj)
            self.assertEqual(ins.returncode, 0, ins.stdout + ins.stderr)
            self.assertTrue((proj / ".agents" / "skills" / "agent-loops" / "SKILL.md").exists())
            self.assertTrue((proj / ".agents" / "skills" / "agent-loops" / ".adapters-runners.json").exists())
            # Project symlink MUST be relative (portable across moves/containers)
            self.assertEqual(os.readlink(proj / ".claude" / "skills" / "agent-loops"), "../../.agents/skills/agent-loops")

            # Remove one symlink manually, then run --uninstall without --source (must NOT abort under set -eu!)
            (proj / ".claude" / "skills" / "agent-loops").unlink()
            uni = run(["sh", str(ROOT / "install.sh"), "--project", "--uninstall"], proj)
            self.assertEqual(uni.returncode, 0, uni.stdout + uni.stderr)
            self.assertFalse((proj / ".agents" / "skills" / "agent-loops").exists())
            self.assertFalse((proj / ".cursor" / "skills" / "agent-loops").exists())

    def test_12_ui_audit_static_traps_red_before_green_after(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            site = Path(td) / "site"
            site.mkdir()

            # Red-before: trigger all 4 compounded UI traps
            (site / "index.html").write_text(
                '<!doctype html><html><head><link rel="stylesheet" href="styles.css"></head>'
                '<body><header><button><svg viewBox="0 0 24 24"></svg></button></header>'
                '<script src="app.js"></script></body></html>\n',
                encoding="utf-8",
            )
            (site / "styles.css").write_text(
                "html, body { overflow-x: hidden; }\n"
                "@media (max-width: 640px) { .grid { grid-template-columns: 1fr; } }\n",
                encoding="utf-8",
            )
            r_bad = run([PY, str(SCRIPTS / "ui-audit-check.py"), "--dir", str(site), "--json"], site)
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)
            bad_out = json.loads(r_bad.stdout)
            rules = {f["rule"] for f in bad_out["findings"]}
            self.assertEqual(
                rules,
                {"svg_missing_dimensions", "uncached_local_asset", "overflow_x_hidden_root", "responsive_bare_1fr"},
            )

            # Green-after: fix all 4 traps
            (site / "index.html").write_text(
                '<!doctype html><html><head><link rel="stylesheet" href="styles.css?v=1.0"></head>'
                '<body><header><button><svg width="16" height="16" viewBox="0 0 24 24"></svg></button></header>'
                '<script src="app.a1b2c3d4.js"></script></body></html>\n',
                encoding="utf-8",
            )
            (site / "styles.css").write_text(
                "html, body { overflow-x: clip; }\n"
                "@media (max-width: 640px) { .grid { grid-template-columns: minmax(0, 1fr); } }\n",
                encoding="utf-8",
            )
            r_ok = run([PY, str(SCRIPTS / "ui-audit-check.py"), "--dir", str(site), "--json"], site)
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            self.assertEqual(json.loads(r_ok.stdout)["status"], "PASS")

        # Also verify our own docs/ site passes ui-audit-check cleanly
        if (ROOT / "docs").is_dir():
            r_docs = run([PY, str(SCRIPTS / "ui-audit-check.py"), "--dir", str(ROOT / "docs"), "--json"], ROOT)
            self.assertEqual(r_docs.returncode, 0, r_docs.stdout + r_docs.stderr)
            self.assertEqual(json.loads(r_docs.stdout)["status"], "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
