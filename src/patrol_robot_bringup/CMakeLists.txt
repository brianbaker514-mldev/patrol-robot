cmake_minimum_required(VERSION 3.16)
project(patrol_robot_bringup NONE)   # no C++ here: no compiler needed
find_package(ament_cmake REQUIRED)
install(DIRECTORY launch config rviz udev DESTINATION share/${PROJECT_NAME})
ament_package()
