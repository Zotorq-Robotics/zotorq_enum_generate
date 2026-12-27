cmake_minimum_required(VERSION 3.12)
project(zotorq_enum_generate VERSION 0.2.0)

include(CMakePackageConfigHelpers)

install(
  PROGRAMS scripts/enum_generate.py
  DESTINATION share/${PROJECT_NAME}/scripts
)

install(
  FILES cmake/zotorq_enum_generate.cmake
  DESTINATION share/${PROJECT_NAME}/cmake
)

configure_package_config_file(
  cmake/zotorq_enum_generateConfig.cmake.in
  "${CMAKE_CURRENT_BINARY_DIR}/zotorq_enum_generateConfig.cmake"
  INSTALL_DESTINATION share/${PROJECT_NAME}/cmake
)

write_basic_package_version_file(
  "${CMAKE_CURRENT_BINARY_DIR}/zotorq_enum_generateConfigVersion.cmake"
  VERSION ${PROJECT_VERSION}
  COMPATIBILITY SameMajorVersion
)

install(
  FILES
    "${CMAKE_CURRENT_BINARY_DIR}/zotorq_enum_generateConfig.cmake"
    "${CMAKE_CURRENT_BINARY_DIR}/zotorq_enum_generateConfigVersion.cmake"
  DESTINATION share/${PROJECT_NAME}/cmake
)

include(CTest)
if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  # 生成器测试 G1–G8；G4 以本包的 C++ 编译器编译生成物
  add_test(
    NAME test_enum_generate
    COMMAND "${Python3_EXECUTABLE}" -m pytest
      "${CMAKE_CURRENT_SOURCE_DIR}/test/test_enum_generate.py"
  )
  set_tests_properties(test_enum_generate PROPERTIES
    ENVIRONMENT "CXX=${CMAKE_CXX_COMPILER}"
    TIMEOUT 300
  )
endif()
