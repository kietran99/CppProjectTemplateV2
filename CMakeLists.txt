cmake_minimum_required(VERSION 3.28.2)

file(STRINGS VERSION LIB_VERSION LIMIT_COUNT 1)

if(NOT LIB_VERSION MATCHES [[^[0-9]+\.[0-9]+\.[0-9]+$]])
  message(FATAL_ERROR "Version must be in x.y.z format")
endif()

file(STRINGS LIB_KIND lib_kind LIMIT_COUNT 1)

project(burd-lib VERSION ${LIB_VERSION} LANGUAGES CXX)
set(namespace_name burd)

list(APPEND CMAKE_MODULE_PATH ${CMAKE_CURRENT_SOURCE_DIR}/cmake)
include(CompilerWarnings)

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(LIB_BUILD_TESTING "Build automated tests" ${PROJECT_IS_TOP_LEVEL})

if(PROJECT_IS_TOP_LEVEL AND MSVC AND NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
  message(FATAL_ERROR
    "32-bit MSVC build detected (CMAKE_SIZEOF_VOID_P=${CMAKE_SIZEOF_VOID_P}). "
    "This project supports 64-bit only.\n"
    "Configure from an x64 shell "
    "(vcvars64.bat, or \"x64 Native Tools Command Prompt\"), "
    "and delete this build directory first: option() values are cache-sticky.")
endif()

string(MAKE_C_IDENTIFIER "${PROJECT_NAME}" lib_macro_prefix)
string(TOUPPER "${lib_macro_prefix}" lib_macro_prefix)

if(lib_kind STREQUAL "header-library")
  set(lib_type INTERFACE)
  set(scope_keyword INTERFACE)
  set(lib_sources "")
  set(lib_definitions ${lib_macro_prefix}_HEADER_ONLY)
  set(arch_independent ARCH_INDEPENDENT)
elseif(lib_kind STREQUAL "static-library")
  set(lib_type STATIC)
  set(scope_keyword PUBLIC)
  set(lib_sources src/stub.cpp)
  set(lib_definitions "")
  set(arch_independent "")
else()
  message(FATAL_ERROR
    "LIB_KIND must be 'static-library' or 'header-library', got '${lib_kind}'")
endif()

add_library(${PROJECT_NAME} ${lib_type} ${lib_sources})

set_target_properties(${PROJECT_NAME}
  PROPERTIES
    DEBUG_POSTFIX "d"
)

# Keep equal to check_min_cppstd() in conanfile.py.
target_compile_features(${PROJECT_NAME}
  ${scope_keyword}
    cxx_std_20
)

target_compile_definitions(${PROJECT_NAME}
  ${scope_keyword}
    ${lib_definitions}
)

target_sources(${PROJECT_NAME}
  ${scope_keyword}
    FILE_SET HEADERS
    BASE_DIRS include
    FILES
      include/${PROJECT_NAME}/stub.h
)

include(GNUInstallDirs)

install(
  TARGETS ${PROJECT_NAME}
  EXPORT ${PROJECT_NAME}-targets
  FILE_SET HEADERS
)

install(
  EXPORT ${PROJECT_NAME}-targets
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/${PROJECT_NAME}
  NAMESPACE ${namespace_name}::
)

include(CMakePackageConfigHelpers)

write_basic_package_version_file(
  ${CMAKE_CURRENT_BINARY_DIR}/${PROJECT_NAME}-config-version.cmake
  COMPATIBILITY SameMinorVersion
  ${arch_independent}
)

install(
  FILES
    cmake/${PROJECT_NAME}-config.cmake
    ${CMAKE_CURRENT_BINARY_DIR}/${PROJECT_NAME}-config-version.cmake
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/${PROJECT_NAME}
)

add_library(${namespace_name}::${PROJECT_NAME} ALIAS ${PROJECT_NAME})

if(LIB_BUILD_TESTING)
  enable_testing()
  add_subdirectory(test)
endif()
