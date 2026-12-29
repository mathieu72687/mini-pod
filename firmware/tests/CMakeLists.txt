cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(mini_pod_tests C)

target_include_directories(app PRIVATE ../../core ../src)
target_sources(app PRIVATE ../../core/pod.c ../src/frames.c src/test_pod.c src/test_frames.c)
