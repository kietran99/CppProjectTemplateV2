"""Prove every library kind builds, passes its tests and packages, without touching the committed
LIB_KIND.

For each kind, a throwaway `git worktree` of HEAD is created and the kind is written into that
copy's LIB_KIND. Each build type is then checked twice:

- the developer workflow: a fresh `conan install`, configure, build and test, through the presets;
- the package workflow: `conan create`, then a check that the build left the shared source folder
  in the Conan cache byte-identical to what was exported (the promise `no_copy_source` makes).

Both use the committed conan.lock, and fail if it is missing or does not list a dependency.

The copy is always removed afterwards. Only committed files are checked, exactly as a fresh clone
would see them.

Run it from an x64 developer shell (the same one the presets need):

    python scripts/check_kinds.py                     # every kind, Debug and Release
    python scripts/check_kinds.py header-library      # one kind
    python scripts/check_kinds.py --build-type Debug  # one build type

It refuses to run while anything is uncommitted, new files included (exit 2); --allow-dirty
overrides. Files that git ignores do not count.

Side effect: every kind is created as the same name/version, so the kind checked last becomes the
latest recipe revision in your Conan cache, and that is what local consumers will resolve.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

KINDS = ("static-library", "header-library")
BUILD_TYPES = ("Debug", "Release")
PRESETS = {"Debug": "dev-debug", "Release": "dev-release"}
LOCKFILE_ARG = "--lockfile=conan.lock"


class CheckFailed(Exception):
    pass


def run(cmd: list[str], cwd: Path) -> None:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def run_stdout(cmd: list[str], cwd: Path) -> str:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    return subprocess.run(
        cmd, cwd=cwd, check=True, stdout=subprocess.PIPE, text=True
    ).stdout


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def check_toolchain_exists(copy: Path, preset: str) -> None:
    presets = json.loads((copy / "CMakePresets.json").read_text(encoding="utf-8"))
    toolchains = [
        entry.get("toolchainFile")
        for entry in presets["configurePresets"]
        if entry["name"] == preset
    ]
    if not toolchains or not toolchains[0]:
        raise CheckFailed(
            f"preset '{preset}' sets no toolchainFile in CMakePresets.json"
        )
    toolchain = Path(toolchains[0].replace("${sourceDir}", str(copy)))
    if not toolchain.is_file():
        raise CheckFailed(
            f"conan install did not write {toolchain}, which preset '{preset}' expects. "
            "The presets assume cmake_layout's default build/<build_type> folder: check "
            "layout() in conanfile.py and any tools.cmake.cmake_layout:* conf."
        )


def create_package(copy: Path, build_type: str, name: str) -> str:
    output = run_stdout(
        [
            "conan",
            "create",
            ".",
            "-s",
            f"build_type={build_type}",
            LOCKFILE_ARG,
            "--format=json",
        ],
        cwd=copy,
    )
    nodes = json.loads(output)["graph"]["nodes"].values()
    created = [node for node in nodes if node.get("name") == name]
    if len(created) != 1:
        refs = [node["ref"] for node in created]
        raise CheckFailed(
            f"expected one '{name}' node in the conan create graph, got {refs}"
        )
    node = created[0]
    if node.get("binary") != "Build":
        raise CheckFailed(
            f"conan create did not build {node['ref']} (binary: {node.get('binary')}),"
            " so it proves nothing"
        )
    return node["ref"]


def check_sources_untouched(ref: str, cwd: Path) -> None:
    exported, source = (
        Path(
            run_stdout(
                ["conan", "cache", "path", ref, "--folder", folder], cwd=cwd
            ).strip()
        )
        for folder in ("export_source", "source")
    )
    cmd = ["git", "diff", "--no-index", "--stat", str(exported), str(source)]
    print(f"\n$ {' '.join(cmd)}", flush=True)
    code = subprocess.run(cmd, cwd=cwd, check=False).returncode
    if code == 1:
        raise CheckFailed(
            f"the build of {ref} wrote into its shared source folder {source}"
            f" (compared with {exported}); a build must only write into its build folder"
        )
    if code != 0:
        raise CheckFailed(f"git diff --no-index failed with exit code {code}")


def remove_worktree(repo: Path, copy: Path) -> None:
    cmd = ["git", "worktree", "remove", "--force", str(copy)]
    print(f"\n$ {' '.join(cmd)}", flush=True)
    code = subprocess.run(cmd, cwd=repo, check=False).returncode
    if code != 0:
        print(
            f"WARNING: could not remove the worktree {copy} (exit code {code}, see git's"
            " message above). On Windows a file in it is often still locked: delete the"
            " folder, then run `git worktree prune`.",
            file=sys.stderr,
        )


def check_kind(repo: Path, kind: str, build_types: list[str]) -> None:
    copy = Path(tempfile.mkdtemp(prefix=f"check-{kind}-"))
    copy.rmdir()
    run(["git", "worktree", "add", "--detach", str(copy), "HEAD"], cwd=repo)
    try:
        (copy / "LIB_KIND").write_text(f"{kind}\n", encoding="utf-8", newline="\n")
        name = json.loads(
            run_stdout(["conan", "inspect", ".", "--format=json"], cwd=copy)
        )["name"]
        for build_type in build_types:
            preset = PRESETS[build_type]
            run(
                [
                    "conan",
                    "install",
                    ".",
                    "-s",
                    f"build_type={build_type}",
                    LOCKFILE_ARG,
                    "--build=missing",
                ],
                cwd=copy,
            )
            check_toolchain_exists(copy, preset)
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
            ref = create_package(copy, build_type, name)
            check_sources_untouched(ref, cwd=copy)
    finally:
        remove_worktree(repo, copy)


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
        help="run even though there are uncommitted changes or new files (they are NOT checked)",
    )
    args = parser.parse_args()
    kinds = args.kinds or list(KINDS)
    if unknown := [kind for kind in kinds if kind not in KINDS]:
        parser.error(
            f"unknown kind(s): {', '.join(unknown)}; choose from {', '.join(KINDS)}"
        )
    build_types = args.build_type or list(BUILD_TYPES)

    repo = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()).strip())
    if dirty := git("status", "--porcelain", "--untracked-files=normal", cwd=repo):
        if not args.allow_dirty:
            print(
                f"ERROR: this script checks HEAD only, but there are uncommitted changes or"
                f" new files:\n{dirty}"
                f"Commit them (or ignore them) first, or pass --allow-dirty to check HEAD anyway.",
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
        except CheckFailed as error:
            print(f"FAILED ({kind}): {error}", file=sys.stderr)
            failed.append(kind)

    print("\n===== summary =====")
    for kind in kinds:
        print(f"{kind}: {'FAILED' if kind in failed else 'passed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
