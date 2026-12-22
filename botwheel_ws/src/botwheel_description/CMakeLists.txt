cmake_minimum_required(VERSION 3.8)
project(botwheel_description)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch meshes urdf DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  ament_add_pytest_test(test_urdf test/test_urdf.py)
  add_launch_test(test/test_bringup.py TIMEOUT 120)
endif()

ament_package()
