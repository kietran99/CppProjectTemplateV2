import os

from conan import ConanFile
from conan.tools.build import can_run
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout


class PackageTestRecipe(ConanFile):
    settings = "os", "compiler", "build_type", "arch"
    _default_generator = "Ninja"

    def requirements(self):
        # requires is None on the ConanFile class; Conan binds it at runtime.
        self.requires(self.tested_reference_str)  # ty: ignore[not-callable]

    def layout(self):
        cmake_layout(self, generator=self._default_generator)

    def generate(self):
        deps = CMakeDeps(self)
        deps.generate()
        tc = CMakeToolchain(self, generator=self._default_generator)
        # ty infers str from Conan's default; None is the documented way to disable it.
        tc.user_presets_path = None  # ty: ignore[invalid-assignment]
        tc.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def test(self):
        if can_run(self):
            # cpp is None on the ConanFile class; Conan binds it at runtime.
            cmd = os.path.join(self.cpp.build.bindir, "package-test")  # ty: ignore[missing-union-attribute]
            self.run(cmd, env="conanrun")
