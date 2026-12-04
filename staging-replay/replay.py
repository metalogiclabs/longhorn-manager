"""Replay four Longhorn source trees in a clean, disposable detached checkout."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

BASE = "cec1f1f70c3b8237eff4af9cdee945bf6b17fda6"
READ_PARENT = "69f97b2dd2f8dbb65bb5c97c2fbbbac63a4abc9d"
READ_HEAD = "acf6ac7e5636e481c11f96308c4856f54a80217d"
STAGING = "9dcb6c689fa819b0fd49e9a203bc694c6c41a646"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repo = args.checkout.resolve()
    out = args.output.resolve()
    here = Path(__file__).resolve().parent
    if out.is_relative_to(repo):
        raise ValueError("Select an output directory outside the source checkout")
    if here.is_relative_to(repo):
        raise ValueError("Keep this evidence directory outside the disposable checkout")

    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", repo, *args], **kwargs)

    original = git("rev-parse", "HEAD").decode().strip()
    if git("branch", "--show-current").strip() or git("status", "--porcelain"):
        raise ValueError("Use a clean, detached checkout")
    records = json.loads((here / "results.json").read_text())
    patch = git("diff", "--binary", READ_PARENT, READ_HEAD)
    out.mkdir(parents=True, exist_ok=False)

    def with_readability(parent):
        env = dict(os.environ, GIT_INDEX_FILE=str(out / "integration.index"))
        git("read-tree", parent, env=env)
        git("apply", "--cached", "--whitespace=nowarn", "-", input=patch, env=env)
        tree = git("write-tree", env=env).decode().strip()
        return git("-c", "user.name=Verification fixture", "-c", "user.email=fixture@localhost",
                   "commit-tree", tree, "-p", parent, "-m", "Local compatibility test").decode().strip()

    snapshots = {"master": BASE, "5243-rebased": with_readability(BASE),
                 "metalogic": STAGING, "both": with_readability(STAGING)}
    try:
        for name, sha in snapshots.items():
            record = records[name]
            if git("rev-parse", sha + "^{tree}").decode().strip() != record["tree"]:
                raise ValueError(f"Source tree differs for {name}")
            git("switch", "--quiet", "--detach", sha)
            overlay = out / name
            subprocess.run([sys.executable, here / "build_overlay.py", repo, overlay], check=True)
            cmd = [os.environ.get("GO", "go"), "test", "-mod=vendor", "-p", "1", "-vet=off",
                   "-overlay=" + str(overlay / "overlay.json"), "./csi",
                   "-run", "^TestResearchVolumeHistory$", "-count=3", "-v"]
            log = out / (name + ".log")
            with log.open("w") as stream:
                subprocess.run(cmd, cwd=repo, stdout=stream, stderr=subprocess.STDOUT, check=True)
            rows = [json.loads(line[6:]) for line in log.read_text().splitlines()
                    if line.startswith("TRIAL ")]
            if rows != record["observations"] * record["repetitions"]:
                raise ValueError(f"Native observations differ for {name}. See {log}")
            print(f"{name} passed {len(rows)} observations", flush=True)
    finally:
        git("switch", "--quiet", "--detach", original)


if __name__ == "__main__":
    main()
