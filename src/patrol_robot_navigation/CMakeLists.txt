cmake_minimum_required(VERSION 3.16)
project(patrol_robot_navigation NONE)   # no C++ here: no compiler needed
find_package(ament_cmake REQUIRED)
install(DIRECTORY config maps routes DESTINATION share/${PROJECT_NAME})
install(PROGRAMS scripts/import_old_map scripts/patrol_route DESTINATION lib/${PROJECT_NAME})
ament_package()
