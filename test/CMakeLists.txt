find_package(doctest REQUIRED)

add_executable(${PROJECT_NAME}-tests stub.test.cpp)

burd_set_warnings(${PROJECT_NAME}-tests)

target_link_libraries(${PROJECT_NAME}-tests
  PRIVATE
    doctest::doctest
    ${namespace_name}::${PROJECT_NAME}
)

include(doctest OPTIONAL RESULT_VARIABLE doctestFound)
if(COMMAND doctest_discover_tests)
  doctest_discover_tests(${PROJECT_NAME}-tests)
else()
  if(doctestFound STREQUAL NOTFOUND)
    message(WARNING "doctest.cmake wasn't found on CMAKE_MODULE_PATH.
      Falling back to running a single test entry. See ctest -N.")
  else()
    message(WARNING "doctest_discover_tests wasn't defined in doctest.cmake.
      Falling back to running a single test entry. See ctest -N.")
  endif()
  add_test(NAME fallback COMMAND ${PROJECT_NAME}-tests)
endif()
