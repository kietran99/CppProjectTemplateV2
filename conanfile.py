import os
import re

from conan import ConanFile
from conan.errors import ConanException
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import collect_libs, copy, load

_LIB_KINDS = ("static-library", "header-library")


def _first_line(conanfile: ConanFile, file_name: str) -> str:
    # recipe_folder is None on the ConanFile class; Conan sets it when it loads the recipe.
    path = os.path.join(conanfile.recipe_folder, file_name)  # ty: ignore[no-matching-overload]
    lines = load(conanfile, path).splitlines()
    return lines[0] if lines else ""


def _should_skip_test(conanfile: ConanFile) -> bool:
    conf_name = "tools.build:skip_test"
    # conf is None on the ConanFile class; Conan binds it at runtime.
    return conanfile.conf.get(conf_name, default=False, check_type=bool)  # ty: ignore[missing-union-attribute]


class BurdRecipe(ConanFile):
    name = "burd-lib"
    license = "MIT"
    settings = "os", "compiler", "build_type", "arch"

    exports = "LIB_KIND"
    exports_sources = (
        "CMakeLists.txt",
        "cmake/**",
        "include/**",
        "src/**",
        "test/**",
        "LICENSE",
        "LIB_KIND",
        "VERSION",
    )
    # Promise: the build never writes into the source folder all binaries share.
    # scripts/check_kinds.py verifies it; set this to False and that check can never fail.
    no_copy_source = True
    _default_generator = "Ninja"

    def init(self):
        lib_kind = _first_line(self, "LIB_KIND")
        if lib_kind not in _LIB_KINDS:
            raise ConanException(
                f"LIB_KIND must be one of {', '.join(_LIB_KINDS)}, got '{lib_kind}'"
            )
        self.package_type = lib_kind

    def set_version(self):
        version = _first_line(self, "VERSION")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise ConanException("Version must be in x.y.z format")
        self.version = version

    def build_requirements(self):
        if not _should_skip_test(self):
            # test_requires is None on the ConanFile class; Conan binds it at runtime.
            self.test_requires("doctest/2.4.12")  # ty: ignore[not-callable]

    def layout(self):
        cmake_layout(self, generator=self._default_generator)

    def generate(self):
        deps = CMakeDeps(self)
        deps.generate()
        tc = CMakeToolchain(self, generator=self._default_generator)
        # ty infers str from Conan's default; None is the documented way to disable it.
        tc.user_presets_path = None  # ty: ignore[invalid-assignment]
        if _should_skip_test(self):
            tc.cache_variables["LIB_BUILD_TESTING"] = False
        tc.generate()

    def validate(self):
        # Keep equal to cxx_std_<N> in CMakeLists.txt.
        check_min_cppstd(self, 20)

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
        cmake.ctest(["--output-on-failure", "--no-tests=error"])

    def package_id(self):
        if self.package_type == "header-library":
            # info starts as None; Conan fills it in before it calls package_id().
            self.info.clear()  # ty: ignore[missing-union-attribute]

    def package(self):
        cmake = CMake(self)
        cmake.install()
        license_file_path = "LICENSE"
        copies = copy(
            self,
            license_file_path,
            src=self.source_folder,
            dst=os.path.join(self.package_folder, "licenses"),
        )
        if not copies:
            raise ConanException(
                f'{license_file_path} was not found in {self.source_folder}. Check "exports_sources"'
            )

    def package_info(self):
        self.cpp_info.set_property("cmake_target_name", "burd::burd-lib")
        self.cpp_info.libs = collect_libs(self)
        self.cpp_info.defines = (
            ["BURD_LIB_HEADER_ONLY"] if self.package_type == "header-library" else []
        )
