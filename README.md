# burd-lib

One-line description of what this library does.

**Status:** early development. Not yet released.

## Platforms
Linux and Windows. macOS is not currently tested or supported.

## Library kind

`LIB_KIND` holds exactly one line: `static-library` or `header-library` (Conan `package_type`
values). It is decided once, when the library is created — compiled whenever the library has
sources, header-only only when it is all headers — and is never a choice for consumers: there is no
CMake option, `-D` override or Conan option for it. Both `CMakeLists.txt` and `conanfile.py` read it
and reject any other value.

For a `header-library`, also delete `src/` and the compiled branch of each `#if <LIB>_HEADER_ONLY`
in the headers; for a `static-library`, delete the header-only branch.

The template itself keeps `static-library` committed and proves both kinds without editing the file:

```sh
python scripts/check_kinds.py            # both kinds, Debug and Release, from an x64 dev shell
```

It checks **HEAD only** — each kind runs in a throwaway `git worktree` — so it refuses to run (exit
2) while anything is uncommitted, new files included; commit first, or pass `--allow-dirty`.

## Dependency lockfile

`conan.lock` pins the exact recipe revision of every dependency, which a version number alone does
not: a recipe can change while its version stays the same. It does not pin the compiler, the C++
standard or the build type (those come from the Conan profile and `-s`), and it is not part of the
package, so consumers never get it. Conan ignores a missing `conan.lock` without a message;
`scripts/check_kinds.py` fails instead.

Change it on purpose only, with tests enabled (`tools.build:skip_test` drops doctest from the
list), and commit it together with the recipe:

```sh
# after changing a version in conanfile.py
conan lock create . -s build_type=Debug --lockfile-clean
# same versions, newest revisions: ignore the old lockfile and the local cache
conan lock create . -s build_type=Debug --lockfile="" --update
```

A library made from this template keeps this file and updates it while doctest is its only
dependency. Once it has dependencies of its own, it creates its own lockfile with the second command.

## Renaming a library made from this template

A library has **two independent names**. Choose both before editing anything:

| Root | Here | Form | Feeds |
|---|---|---|---|
| Library name | `burd-lib` | lower-case, `-` allowed | CMake project and target, Conan package, header folder, macro prefix |
| Namespace | `burd` | valid C++ identifier | C++ `namespace`, the `<ns>::` prefix on CMake targets, CMake helper-function prefix |

The namespace is **not** derived from the library name. `burd-lib` → `burd` is a choice: a C++
namespace cannot contain `-`, and dropping `-lib` is convention, not a rule.

**Within CMake**, each root is set once, at the top of `CMakeLists.txt`, and everything else
reads it rather than repeating it:

- `project(<lib>)` → `PROJECT_NAME`: the library and test targets, the export set, the installed
  package files (`lib/cmake/<lib>/<lib>-config.cmake` and friends) and the header path given to
  `target_sources`;
- the macro prefix (`BURD_LIB`) is computed from `PROJECT_NAME`: every character a C identifier
  cannot hold becomes `_`, then the result is upper-cased. Don't start the library name with a
  digit — the prefix would become a reserved `_X…` identifier;
- `set(namespace_name <ns>)` → the `<ns>::` prefix on the exported target and its build-tree alias.

**Everything else is literal** and changes by hand — Conan, the preprocessor, file names and
plain-text config cannot read CMake variables:

- `conanfile.py` — the package `name` (Conan 2 refuses upper-case names at export), the recipe
  class name and, in `package_info()`, the `<ns>::<lib>` target name and `<LIB>_HEADER_ONLY`;
- `test_package/CMakeLists.txt` — `find_package(<lib>)` and the `<ns>::<lib>` it links: it is a
  separate consumer project, so it cannot read the two roots;
- the `include/<lib>/` folder — it must match `project()` exactly, because CMake builds the header
  path from `PROJECT_NAME` — and every `#include "<lib>/..."`;
- `cmake/<lib>-config.cmake` — its file name (CMake installs `cmake/${PROJECT_NAME}-config.cmake`)
  and the `<lib>-targets.cmake` it includes: it runs inside the consumer's project, where
  `PROJECT_NAME` is not this library's name;
- `<LIB>_HEADER_ONLY` in headers — the preprocessor cannot compute a name;
- `namespace <ns>` and `<ns>::` in C++ sources and tests;
- the `<ns>_`-prefixed CMake helper functions — their definitions in `cmake/` and every call;
- `HeaderFilterRegex` in `.clang-tidy`;
- the test program's name, `<lib>-tests`, in the `coverage` job of `.github/workflows/ci.yml`;
- this README's title.

Anything new that names the library or the namespace — packaging code included — adds a line to
this list or reads from one of the two roots. After a rename, `git grep -i -e burd` must return
nothing.
