clone: clone_blender clone_medusa clone_freecad clone_gtest clone_nng clone_nlohman_json
	mkdir temp
	git clone --recursive git@github.com:abseil/abseil-cpp.git temp/abseil-cpp
	git clone --recursive git@github.com:meta/rocksdb.git temp/rocksdb
	git clone --recursive git@github.com:kitware/cmake.git temp/cmake
	git clone --recursive git@github.com:mfem/mfem.git temp/mfem
	git clone --recursive git@github.com:LBANN/lbann.git temp/lbann
	git clone --recursive git@github.com:llnl/ddcMD.git temp/ddcMD
	git clone --recursive https://gitlab.cern.ch/Yarr/Yarr.git temp/Yarr
	git clone --recursive git@github.com:darktable-org/darktable.git temp/darktable
	git clone --recursive git@github.com:nanomq/nanomq.git temp/nanomq
	git clone --recursive git@github.com:rr-debugger/rr.git temp/rr
	git clone --recursive git@github.com:GreycLab/gmic.git temp/gmic
	git clone --recursive git@github.com:libarchive/libarchive.git temp/libarchive
	git clone --recursive git@github.com:capnproto/capnproto.git temp/capnproto
	git clone --recursive git@github.com:ogdf/ogdf.git temp/ogdf

clone_blender:
	git clone --recursive https://projects.blender.org/blender/blender.git temp/blender
	cd temp/blender
	git lfs pull
	cd -

clone_medusa:
	git clone --recursive git@github.com:wisk/medusa.git temp/medusa

clone_freecad:
	git clone --recursive git@github.com:FreeCAD/FreeCAD.git temp/freecad

clone_gtest:
	git clone --recursive git@github.com:google/googletest.git temp/gtest

clone_nng:
	git clone --recursive git@github.com:nanomsg/nng.git temp/nng

clone_nlohman_json:
	git clone --recursive git@github.com:nlohmann/json.git temp/nlohman_json

# blender makes a good graph
configure_blender:
	mkdir -p temp/blender/build/
	cmake_graph setup -B temp/blender/build
	# cmake -S temp/blender -B temp/blender/build
	# Detected incomplete startup blend, likely due to missing Git LFS checkout.
	# sudo apt install git-lfs
	# cd temp/blender
	# git lfs pull
	# also:
	# The minimum supported version of GCC is 14.0.0, found C compiler: 13.3.0
	# JPEG library is missing
	# for dependencies, run from the temp/blender directory:
	# ./build_files/linux/install_linux_packages.py
	# it asks for sudo access to update packages info - you can just run apt
	# JPEG is still missing
	# cd temp/blender
	# make update
	# Configuring done (13.3s)
	# excellent
	CC=clang CXX=clang++ cmake -S temp/blender -B temp/blender/build

# medusa makes a very simple graph
configure_medusa:
	mkdir -p temp/medusa/build/
	cmake_graph setup -B temp/medusa/build
	#cmake -S temp/medusa -B temp/medusa/build
	# "Found Boost" but it also depends on fmt
	# apt install libfmt-dev
	# and "PEGTL"? tao-pegtl-dev
	# README says:
	# Medusa requires the following libraries:
	# boost >= 1.55 (system, filesystem, thread, date_time),
	# OGDF (required git), and Qt5 >= 5.2 for the GUI.
	# You also need CMake for compilation and a C++11 compiler (VS2015 update 2 on Windows).
	# Git is optional but allows to clone remote repository for specific features,
	# see Compilation/Options.
	# I am ignoring the OGDF bit, and just re-running the CMake configure step.
	# libsqlite3-dev
	# patched src/db/sqlite3/CMakeLists.txt to use pkg_check_modules
	# and it configures
	# something (pybind11?) warning-asks for LLVM_ROOT
	CC=clang CXX=clang++ cmake -S temp/medusa -B temp/medusa/build

# hard to configure but the graph is great
# it is like abseil but more structured
configure_freecad:
	mkdir -p temp/freecad/build/
	cmake_graph setup -B temp/freecad/build
	CC=clang CXX=clang++ cmake -S temp/freecad -B temp/freecad/build
	# warns about missing doxygen
	# errors on no yaml-cpp
	# sudo apt install libyaml-cpp-dev doxygen
	# and no Qt6
	# sudo apt install qt6-base-dev
	# XercesC
	# lets try libxmltooling-dev - works
	# OCC apt install "libocct-*-dev"
	# VTK libvtk9-dev
	# all heavy stuff
	# libmedc-dev
	# huh, SWIG
	# Qt6 is found but it set Qt6_FOUND to FALSE so package "Qt6" is considered to be NOT FOUND.
	# Reason given by package:
	# Failed to find required Qt component "LinguistTools".
	# apt install qt6-l10n-tools
	# no, it is shipped in qt6-tools-dev
	# SvgWidgets qt6-svg-dev
	# HarfBuzz apt install libharfbuzz-dev
	# I have OpenGL already. It complains about no PySide6, and no Shiboken6, etc.
	# LARK
	# not apt install python3-lark
	# pip install lark - it is in venv
	# now gtest libgtest-dev
	# and libgmock-dev

configure_gtest:
	mkdir -p temp/gtest/build/
	cmake_graph setup -B temp/gtest/build
	CC=clang CXX=clang++ cmake -S temp/gtest -B temp/gtest/build

# LBANN is not worth the effort - it produces a very simple graph
configure_lbann:
	mkdir -p temp/lbann/build/
	cmake_graph setup -B temp/lbann/build
	#cmake -S temp/lbann -B temp/lbann/build -DCMAKE_PREFIX_PATH=$(python -c "import torch;print(torch.utils.cmake_prefix_path)")
	# FindTorch
	# https://docs.pytorch.org/cppdocs/installing.html
	# 136M zip
	# cmake -S temp/lbann -B temp/lbann/build -DCMAKE_PREFIX_PATH=$(./temp/lbann/libtorch)
	# or pip install torch --index-url https://download.pytorch.org/whl/cpu
	# 223M
	# the wrong way: install it with GPU and CUDA
	# or pip install torch
	# 547M (torch) + 404M (nvidia_cublas) + 516M (nvidia_cudnn) + 227M (nvidia_cusolver) + 170M (nvidia_cusparselt) + 305M (nvidia_nccl) and more
	# also pip install numpy
	# Warnings kineto perfetto_sdk
	# pybind11
	#
	# when re-running it from scratch:
	# Your installed Caffe2 version uses CUDA but I cannot find the CUDA libraries.  Please set the proper CUDA prefixes and / or install CUDA.
	# it seemed like pip installed all of CUDA
	# - install cpu version. Which is a shame, maybe CUDA version builds more targets.
	#
	# OK, it runs up to
	# -- Configuring done (1.6s)
	# then it also throws an error:
	# No SOURCES given to target: _lbannv2
	# and there is no reply/ to my codemodel query
	# the sources are added to that target in:
	# temp/lbann/src/lbannv2/python/CMakeLists.txt
	# temp/lbann/src/lbannv2/CMakeLists.txt adds python directory on SKBUILD variable
	# this works:
	cmake -S temp/lbann -B temp/lbann/build -DCMAKE_PREFIX_PATH=$(python -c "import torch;print(torch.utils.cmake_prefix_path)") -DSKBUILD=ON

# mfem is easy to configure and produces a good graph
configure_mfem:
	mkdir -p temp/mfem/build/
	cmake_graph setup -B temp/mfem/build
	cmake -S temp/mfem -B temp/mfem/build

# boost dependency, good graph
configure_yarr:
	mkdir -p temp/Yarr/build/
	cmake_graph setup -B temp/Yarr/build
	cmake -S temp/Yarr -B temp/Yarr/build -DYARR_CONTROLLERS_TO_BUILD=all -DYARR_FRONT_ENDS_TO_BUILD=all
	# depends on Boost:
	# sudo apt install libboost-all-dev
	# also complains about no FELIX, and that FELIX cannot be built with GCC version < 15

configure_nng:
	mkdir -p temp/nng/build/
	cmake_graph setup -B temp/nng/build
	cmake -S temp/nng -B temp/nng/build

configure_nanomq:
	mkdir -p temp/nanomq/build/
	cmake_graph setup -B temp/nanomq/build
	cmake -S temp/nanomq -B temp/nanomq/build

configure_nlohman_json:
	mkdir -p temp/nlohman_json/build/
	cmake_graph setup -B temp/nlohman_json/build
	cmake -S temp/nlohman_json -B temp/nlohman_json/build

configure_darktable:
	mkdir -p temp/darktable/build/
	cmake_graph setup -B temp/darktable/build
	cmake -S temp/darktable -B temp/darktable/build

configure_rr:
	mkdir -p temp/rr/build/
	cmake_graph setup -B temp/rr/build
	cmake -S temp/rr -B temp/rr/build -Ddisable32bit=ON

configure_gmic:
	mkdir -p temp/gmic/build/
	cmake_graph setup -B temp/gmic/build
	cmake -S temp/gmic -B temp/gmic/build

configure_libarchive:
	mkdir -p temp/libarchive/build/
	cmake_graph setup -B temp/libarchive/build
	cmake -S temp/libarchive -B temp/libarchive/build

configure_capnproto:
	mkdir -p temp/capnproto/build/
	cmake_graph setup -B temp/capnproto/build
	# Requires a C++23 compiler and standard library.
	# but it is a C++23 compiler
	# Looking for C++ include print - not found
	# ...
	CC=gcc-14 CXX=g++-14 cmake -S temp/capnproto -B temp/capnproto/build

configure_ogdf:
	mkdir -p temp/ogdf/build/
	cmake_graph setup -B temp/ogdf/build
	cmake -S temp/ogdf -B temp/ogdf/build

configure: configure_blender configure_mfem configure_yarr configure_medusa configure_freecad configure_gtest
	# write the CMake File API queries first
	mkdir -p temp/abseil-cpp/build/
	mkdir -p temp/rocksdb/build/
	mkdir -p temp/cmake/build/
	mkdir -p temp/ddcMD/build/
	#
	cmake_graph setup -B temp/abseil-cpp/build
	cmake_graph setup -B temp/rocksdb/build
	cmake_graph setup -B temp/cmake/build
	cmake_graph setup -B temp/ddcMD/build
	# then configure the projects
	cmake -S temp/abseil-cpp -B temp/abseil-cpp/build
	cmake -S temp/rocksdb -B temp/rocksdb/build
	# cmake dependencies:
	# run their ./bootstrap
	# or
	# apt install libssl-dev libgflags-dev
	cmake -S temp/cmake -B temp/cmake/build
	#
	cmake -S temp/ddcMD -B temp/ddcMD/build
	# depends on MPI FFTW
	# sudo apt install libfftw3-dev libopenmpi-dev openmpi-bin nvidia-cuda-toolkit

configure_clear:
	rm -rf temp/abseil-cpp/build/ temp/cmake/build/ temp/rocksdb/build

plot_cmake:
	cmake_graph graph -B temp/cmake/build --skip-types UTILITY --minlen-factor 2
	mv targetgraph-.svg targetgraph-_cmake.svg

plot_nlohman_json:
	cmake_graph graph -B temp/nlohman_json/build --skip-names "^test-" --skip-types UTILITY
	mv targetgraph-.svg targetgraph-_nlohman_json.svg

plots: plot_cmake plot_nlohman_json
	# the Python scripts call graphviz dot to make the SVG plots
	# apt install graphviz
	#cmake_graph graph -B tryouts/cmake_template/build --skip-types UTILITY --skip-names test_ --frequent-deps-threshold 3
	cmake_graph graph -B temp/rocksdb//build --skip-types UTILITY --skip-names "rocksdb_check|.*test.*"
	mv targetgraph-Debug.svg targetgraph-Debug_rocksdb.svg
	cmake_graph graph -B temp/abseil-cpp/build --skip-types UTILITY --minlen-factor 5
	mv targetgraph-.svg targetgraph-_abseil.svg
	cmake_graph graph -B temp/mfem/build
	mv targetgraph-Release.svg targetgraph-Release_mfem.svg
	cmake_graph graph -B temp/lbann/build
	mv targetgraph-.svg targetgraph-_lbann.svg
	cmake_graph graph -B temp/ddcMD/build
	mv targetgraph-Release.svg targetgraph-Release_ddcMD.svg
	cmake_graph graph -B temp/Yarr/build
	mv targetgraph-.svg targetgraph-_Yarr.svg
	cmake_graph graph -B temp/blender/build
	mv targetgraph-Release.svg targetgraph-Release_blender.svg
	cmake_graph graph -B temp/medusa/build --skip-names "test_.*"
	mv targetgraph-.svg targetgraph-_medusa.svg
	cmake_graph graph -B temp/freecad/build
	mv targetgraph-Release.svg targetgraph-Release_freecad.svg
	cmake_graph graph -B temp/gtest/build
	mv targetgraph-.svg targetgraph-_gtest.svg
	cmake_graph graph -B temp/nng/build
	mv targetgraph-.svg targetgraph-_nng.svg
	cmake_graph graph -B temp/nanomq/build --skip-names '.*_test$$' --skip-directories "nng/tests"
	mv targetgraph-.svg targetgraph-_nanomq.svg
	cmake_graph graph -B temp/darktable/build
	mv targetgraph-RelWithDebInfo.svg targetgraph-RelWithDebInfo_darktable.svg
	# rr has a UTILITY target Generated
	# which makes a 18071 chars long line because of a very long CSS class
	# dot errors to dump an SVG from that:
	# syntax error in line 368 scanning a quoted string (missing endquote? longer than 16384?)
	# and the graph is bad, it's like their CMakeLists is generated or something like that
	#cmake_graph graph -B temp/rr/build --skip-types UTILITY
	#mv targetgraph-Debug.svg targetgraph-Debug_rr.svg
	cmake_graph graph -B temp/gmic/build
	mv targetgraph-Release.svg targetgraph-Release_gmic.svg
	cmake_graph graph -B temp/libarchive/build
	mv targetgraph-Debug.svg targetgraph-Debug_libarchive.svg
	cmake_graph graph -B temp/capnproto/build
	mv targetgraph-.svg targetgraph-_capnproto.svg
	cmake_graph graph -B temp/ogdf/build
	mv targetgraph-Release.svg targetgraph-Release_ogdf.svg

copy:
	#cp targetgraph-Release.svg examples/targetgraph-Release_cmake_template.svg
	cp targetgraph-_cmake.svg examples/targetgraph-_cmake.svg
	cp targetgraph-Debug.svg examples/targetgraph-Debug_rocksdb_notests.svg
	cp targetgraph-_abseil.svg examples/targetgraph-_abseil.svg
	cp targetgraph-Release_mfem.svg examples/
	cp targetgraph-_lbann.svg examples/
	cp targetgraph-Release_ddcMD.svg examples/

rebuild:
	python -m build
	#pip uninstall -y cmake_graph_tests
	#pip install dist/*whl

install:
	pip install --editable .
