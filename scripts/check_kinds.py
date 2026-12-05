"""Prove every library kind builds and passes its tests, without touching the committed LIB_KIND.

For each kind, a throwaway `git worktree` of HEAD is created, the kind is written into that copy's
LIB_KIND, and each build type gets a fresh `conan install`, configure, build and test. The copy is
always removed afterwards. Only committed files are checked, exactly as a fresh clone would see them.

Run it from an x64 developer shell (the same one the presets need):

    python scripts/check_kinds.py                     # every kind, Debug and Release
    python scripts/check_kinds.py header-library      # one kind
    python scripts/check_kinds.py --build-type Debug  # one build type

It refuses to run while tracked files have uncommitted changes (exit 2); --allow-dirty overrides.
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

KINDS = ("static-library", "header-library")
BUILD_TYPES = ("Debug", "Release")
PRESETS = {"Debug": "dev-debug", "Release": "dev-release"}


def run(cmd: list[str], cwd: Path) -> None:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def check_kind(repo: Path, kind: str, build_types: list[str]) -> None:
    copy = Path(tempfile.mkdtemp(prefix=f"check-{kind}-"))
    # mkdtemp creates the folder; git worktree add wants to create it itself.
    copy.rmdir()
    run(["git", "worktree", "add", "--detach", str(copy), "HEAD"], cwd=repo)
    try:
        (copy / "LIB_KIND").write_text(f"{kind}\n", encoding="utf-8", newline="\n")
        for build_type in build_types:
            preset = PRESETS[build_type]
            run(
                [
                    "conan",
                    "install",
                    ".",
                    "-s",
                    f"build_type={build_type}",
                    "--build=missing",
                ],
                cwd=copy,
            )
            run(["cmake", "--preset", preset], cwd=copy)
            run(["cmake", "--build", f"build/{preset}"], cwd=copy)
            run(
                [
                    "ctest",
                    "--test-dir",
                    f"build/{preset}",
                    "--output-on-failure",
                    "--no-tests=error",
                ],
                cwd=copy,
            )
    finally:
        run(["git", "worktree", "remove", "--force", str(copy)], cwd=repo)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "kinds",
        nargs="*",
        metavar="KIND",
        help=f"one of {', '.join(KINDS)} (default: all)",
    )
    parser.add_argument(
        "--build-type",
        choices=BUILD_TYPES,
        action="append",
        help="repeatable (default: all)",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="run even though tracked files have uncommitted changes (they are NOT checked)",
    )
    args = parser.parse_args()
    kinds = args.kinds or list(KINDS)
    if unknown := [kind for kind in kinds if kind not in KINDS]:
        parser.error(
            f"unknown kind(s): {', '.join(unknown)}; choose from {', '.join(KINDS)}"
        )
    build_types = args.build_type or list(BUILD_TYPES)

    repo = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()).strip())
    # Only HEAD is checked, so a dirty tree would let a green run vouch for code it never built.
    # Untracked files are ignored on purpose: docs/ stays untracked by design.
    if dirty := git("status", "--porcelain", "--untracked-files=no", cwd=repo):
        if not args.allow_dirty:
            print(
                f"ERROR: this script checks HEAD only, but tracked files have uncommitted"
                f" changes:\n{dirty}"
                f"Commit them first, or pass --allow-dirty to check HEAD anyway.",
                file=sys.stderr,
            )
            return 2
        print(
            "WARNING: uncommitted changes are NOT checked (--allow-dirty); this tests HEAD only.",
            file=sys.stderr,
        )

    failed = []
    for kind in kinds:
        print(f"\n===== {kind} =====", flush=True)
        try:
            check_kind(repo, kind, build_types)
        except subprocess.CalledProcessError as error:
            print(f"FAILED ({kind}): {' '.join(map(str, error.cmd))}", file=sys.stderr)
            failed.append(kind)

    print("\n===== summary =====")
    for kind in kinds:
        print(f"{kind}: {'FAILED' if kind in failed else 'passed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
