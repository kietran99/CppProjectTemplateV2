import os
import re

from conan import ConanFile
from conan.errors import ConanException
from conan.tools.cmake import CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import load

_LIB_KINDS = ("static-library", "header-library")


def _first_line(conanfile: ConanFile, file_name: str) -> str:
    lines = load(
        conanfile, os.path.join(conanfile.recipe_folder, file_name)
    ).splitlines()
    return lines[0] if lines else ""


class BurdRecipe(ConanFile):
    name = "burd-lib"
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
        self.test_requires("doctest/2.4.12")

    def layout(self):
        cmake_layout(self, generator=self._default_generator)

    def generate(self):
        deps = CMakeDeps(self)
        deps.generate()
        tc = CMakeToolchain(self, generator=self._default_generator)
        tc.user_presets_path = None
        tc.generate()
