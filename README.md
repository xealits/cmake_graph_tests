Adding more info to the `cmake --graphviz` graph. The goal is to make a useful
readable graph that represents where the targets are defined in the project
directories, how they depend on each other, with a compression of
the [bicliques](https://en.wikipedia.org/wiki/Complete_bipartite_graph)
of dependencies into special "hub" nodes,
and show detailed information about the target in the tooltip of the target node.
The detailed information should include the target source files etc.
The graph should provide a rough but sufficiently informative overview of the
project, so that an experienced CMake user can get acquainted with a new project
as easily as possible.

As a representative example, a graph of the targets in [CMake](https://github.com/Kitware/CMake/)
looks like this:

![Graph of targets in cmake](./examples/targetgraph-_cmake.svg)

See more in the project [Gallery](https://github.com/xealits/cmake_codemodel_graphs/wiki/Gallery) on GitHub.

The tool is still in prototyping. The current workflow looks like this:
```shell
git clone --recursive git@github.com:cpp-best-practices/cmake_template.git
cd cmake_template
cmake_graph setup -B build
cmake -S . -B build
...
cmake_graph graph -B build/ --skip-types UTILITY --skip-names "test_.*"
ls targetgraph-Release.svg
```

The idea is to turn it into a `cmake` script and run the graph setup and plotting
in one go together with the CMake configuration. Something like this:
```shell
git clone ...git myproject/
cmake -P codemodel_graphs -S myproject -B myproject/build -DCMAKE_...
```

A proper organisation of the project is coming,
once the UI and the main features are settled.
