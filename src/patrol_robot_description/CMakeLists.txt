cmake_minimum_required(VERSION 3.16)
project(patrol_robot_description NONE)   # no C++ here: no compiler needed
find_package(ament_cmake REQUIRED)
install(DIRECTORY urdf config DESTINATION share/${PROJECT_NAME})
ament_package()
