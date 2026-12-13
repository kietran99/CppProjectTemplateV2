cmake_minimum_required(VERSION 3.28.2)

project(package-test LANGUAGES CXX)

find_package(burd-lib REQUIRED)

add_executable(${PROJECT_NAME} src/main.cpp)

target_link_libraries(${PROJECT_NAME}
  PRIVATE
    burd::burd-lib
)
