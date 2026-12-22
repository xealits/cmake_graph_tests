clone:
	mkdir temp
	git clone --recursive git@github.com:abseil/abseil-cpp.git temp/abseil-cpp
	git clone --recursive git@github.com:meta/rocksdb.git temp/rocksdb
	git clone --recursive git@github.com:kitware/cmake.git temp/cmake
	git clone --recursive git@github.com:mfem/mfem.git temp/mfem
	git clone --recursive git@github.com:LBANN/lbann.git temp/lbann
	git clone --recursive git@github.com:llnl/ddcMD.git temp/ddcMD
	git clone --recursive https://gitlab.cern.ch/Yarr/Yarr.git temp/Yarr

configure:
	# write the CMake File API queries first
	mkdir -p temp/abseil-cpp/build/
	mkdir -p temp/rocksdb/build/
	mkdir -p temp/cmake/build/
	mkdir -p temp/mfem/build/
	mkdir -p temp/lbann/build/
	mkdir -p temp/ddcMD/build/
	mkdir -p temp/Yarr/build/
	#
	cmake_graph setup -B temp/abseil-cpp/build
	cmake_graph setup -B temp/rocksdb/build
	cmake_graph setup -B temp/cmake/build
	cmake_graph setup -B temp/mfem/build
	cmake_graph setup -B temp/lbann/build
	cmake_graph setup -B temp/ddcMD/build
	cmake_graph setup -B temp/Yarr/build
	# then configure the projects
	cmake -S temp/abseil-cpp -B temp/abseil-cpp/build
	cmake -S temp/rocksdb -B temp/rocksdb/build
	# cmake dependencies:
	# run their ./bootstrap
	# or
	# apt install libssl-dev libgflags-dev
	cmake -S temp/cmake -B temp/cmake/build
	cmake -S temp/mfem -B temp/mfem/build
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
	#
	cmake -S temp/ddcMD -B temp/ddcMD/build
	# depends on MPI FFTW
	# sudo apt install libfftw3-dev libopenmpi-dev openmpi-bin nvidia-cuda-toolkit
	cmake -S temp/Yarr -B temp/Yarr/build -DYARR_CONTROLLERS_TO_BUILD=all -DYARR_FRONT_ENDS_TO_BUILD=all
	# depends on Boost:
	# sudo apt install libboost-all-dev
	# also complains about no FELIX, and that FELIX cannot be built with GCC version < 15

configure_clear:
	rm -rf temp/abseil-cpp/build/ temp/cmake/build/ temp/rocksdb/build

plots:
	# the Python scripts call graphviz dot to make the SVG plots
	# apt install graphviz
	#cmake_graph graph -B tryouts/cmake_template/build --skip-types UTILITY --skip-names test_ --frequent-deps-threshold 3
	cmake_graph graph -B temp/cmake/build --skip-types UTILITY --minlen-factor 2
	mv targetgraph-.svg targetgraph-_cmake.svg
	cmake_graph graph -B temp/rocksdb//build --skip-types UTILITY --skip-names "rocksdb_check|.*test.*"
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
