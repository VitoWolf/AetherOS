cmake_minimum_required(VERSION 3.21)
project(aether-control VERSION 1.0.0 LANGUAGES CXX)

file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/../VERSION" AETHER_VERSION LIMIT_COUNT 1)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
include(GNUInstallDirs)
include(CTest)

find_package(Qt6 6.4 REQUIRED COMPONENTS Core Gui Quick Qml QuickControls2 DBus)
find_package(KF6WindowSystem QUIET)

add_library(aether-metrics STATIC src/Metrics.cpp)
target_include_directories(aether-metrics PUBLIC src)
target_compile_options(aether-metrics PRIVATE -Wall -Wextra -Wpedantic)

add_executable(aether-control
    src/main.cpp src/Backend.cpp src/Backend.h src/FileManager.cpp src/FileManager.h src/Previews.cpp src/Previews.h src/Symbols.cpp src/Symbols.h resources.qrc)
target_compile_definitions(aether-control PRIVATE AETHER_CONTROL_VERSION="${AETHER_VERSION}")
target_link_libraries(aether-control PRIVATE aether-metrics
    Qt6::Core Qt6::Gui Qt6::Quick Qt6::Qml Qt6::QuickControls2 Qt6::DBus)
target_compile_options(aether-control PRIVATE -Wall -Wextra -Wpedantic)
if(TARGET KF6::WindowSystem)
    target_link_libraries(aether-control PRIVATE KF6::WindowSystem)
    target_compile_definitions(aether-control PRIVATE AETHER_HAVE_WINDOWEFFECTS=1)
elseif(TARGET KF6::KWindowSystem)
    target_link_libraries(aether-control PRIVATE KF6::KWindowSystem)
    target_compile_definitions(aether-control PRIVATE AETHER_HAVE_WINDOWEFFECTS=1)
endif()

install(TARGETS aether-control RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
install(FILES data/org.aetheros.Control.desktop data/org.aetheros.Power.desktop
    data/org.aetheros.Recovery.desktop data/org.aetheros.Gaming.desktop
    data/org.aetheros.Appearance.desktop data/org.aetheros.Files.desktop
    data/org.aetheros.Welcome.desktop DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
install(FILES data/aether-control.svg DESTINATION ${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps)

if(BUILD_TESTING)
    add_executable(test-metrics tests/test_metrics.cpp)
    target_link_libraries(test-metrics PRIVATE aether-metrics)
    add_test(NAME proc-metrics COMMAND test-metrics)
    add_executable(test-backend tests/test_backend.cpp src/Backend.cpp src/Backend.h)
    target_link_libraries(test-backend PRIVATE aether-metrics Qt6::Core Qt6::Gui Qt6::DBus)
    target_compile_definitions(test-backend PRIVATE AETHER_CONTROL_VERSION="${AETHER_VERSION}")
    add_test(NAME native-backend-policy COMMAND test-backend)
    set_tests_properties(native-backend-policy PROPERTIES TIMEOUT 20)
    add_executable(test-files tests/test_files.cpp src/FileManager.cpp src/FileManager.h)
    target_include_directories(test-files PRIVATE src)
    target_link_libraries(test-files PRIVATE Qt6::Core Qt6::Gui)
    target_compile_options(test-files PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME native-file-operations COMMAND test-files)
    set_tests_properties(native-file-operations PROPERTIES TIMEOUT 30)
    add_executable(test-previews tests/test_previews.cpp src/Previews.cpp src/Previews.h)
    target_include_directories(test-previews PRIVATE src)
    target_link_libraries(test-previews PRIVATE Qt6::Core Qt6::Gui Qt6::Quick)
    add_test(NAME native-preview-boundary COMMAND test-previews)
    set_tests_properties(native-preview-boundary PROPERTIES TIMEOUT 10)
endif()
