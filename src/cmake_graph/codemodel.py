import json
import pydot
from os.path import isfile, join
from collections import namedtuple
import logging

DependenceEdge = namedtuple("DependenceEdge", "source to graph full_dep")


class Project:
    def __init__(self, project_codemodel):
        self._codemodel = project_codemodel
        self._graph = None
        self._project_node = None

        self.projects = None
        self.directories = None
        self.targets = None

    def link_up(self, codemodel_cfg):
        self.projects = set()
        for ind in self._codemodel.get("childIndexes", []):
            self.projects.add(codemodel_cfg.projects[ind])

        self.directories = set()
        for ind in self._codemodel.get("directoryIndexes", []):
            self.directories.add(codemodel_cfg.directories[ind])

        self.targets = set()
        for ind in self._codemodel.get("targetIndexes", []):
            self.targets.add(codemodel_cfg.targets[ind])

    def __getattr__(self, attr_name):
        try:
            return self._codemodel[attr_name]

        except KeyError as err:
            print(f"no {attr_name} in {self._codemodel}")
            raise

    def is_root(self):
        return self._codemodel.get("parentIndex") is None

    def full_dependence(self, target):
        return self.targets.issubset(target.dependencies)

    def get_project_node(self):
        if self._graph is None:
            self._graph = self.get_graph()
        assert self._project_node is not None
        return self._project_node

    def get_graph(self, layout="dot", bgcolor="white", style="dotted"):
        if self._graph is not None:
            return self._graph

        dir_sources = [dr.source for dr in self.directories]

        pr_graph = pydot.Cluster(
            # f"cluster_{pr_name}",
            self.name,
            label=self.name,
            tooltip="\n".join(dir_sources),
            bgcolor=bgcolor,
            layout=layout,
            style=style,
        )
        pr_graph.set("class", "project")

        # add a dummy invisible node per cluster
        # in the case we need an edge pointing at the whole project
        # like when all targets of the project are used
        project_node = pydot.Node(
            f"PROJNODE_{pr_graph.get_name()}",
            label=self.name,
            shape="point",
            style="invis",
        )
        pr_graph.add_node(project_node)
        self._project_node = project_node

        self._graph = pr_graph
        return self._graph


class Directory:
    def __init__(self, directory_codemodel, reply_dir):
        self._codemodel = directory_codemodel
        self._graph = None

        json_fpath = join(reply_dir, directory_codemodel["jsonFile"])
        assert isfile(json_fpath)
        with open(json_fpath, "r") as f:
            self._json = json.load(f)

        self.directories = None
        self.targets = None

    def link_up(self, codemodel_cfg):
        self.directories = set()
        for ind in self._codemodel.get("childIndexes", []):
            self.directories.add(codemodel_cfg.directories[ind])

        self.targets = set()
        for ind in self._codemodel.get("targetIndexes", []):
            self.targets.add(codemodel_cfg.targets[ind])

    def __getattr__(self, attr_name):
        return self._codemodel[attr_name]

    def is_root(self):
        return self._codemodel.get("parentIndex") is None

    def full_dependence(self, target):
        return self.targets.issubset(target.dependencies)

    def get_graph(self, layout="dot"):
        if self._graph is not None:
            return self._graph

        dir_graph = pydot.Cluster(
            self.source,
            label=f"📁 {self.source}",
            labeljust="l",
            layout=layout,
            style="dotted",
            penwidth=0,
        )
        dir_graph.set("class", "directory")

        self._graph = dir_graph
        return self._graph


class Target:
    def __init__(self, target_codemodel, reply_dir):
        # codemodel info
        self._target_codemodel = target_codemodel

        # payload json
        json_fpath = join(reply_dir, target_codemodel["jsonFile"])
        assert isfile(json_fpath)
        with open(json_fpath, "r") as f:
            self._json = json.load(f)

        # the target depends on these
        self.dependencies = set()
        # inverse dependency direction
        self.dependant_targets = set()

    def link_up(self, codemodel_config):
        self.project = codemodel_config.projects[self.projectIndex]
        self.directory = codemodel_config.directories[self.directoryIndex]
        self.targets = codemodel_config.targets

        for dep in self._json.get("dependencies", []):
            dep_id = dep["id"]
            for trg in codemodel_config.targets:
                if trg.id == dep_id:
                    self.dependencies.add(trg)
                    trg._reg_dependant(self)

        self._label = self.name
        self._graph = None
        self._marker = None
        self._usage_count = 0
        self._dep_markers = []

    def _reg_dependant(self, target):
        self.dependant_targets.add(target)

    def __getattr__(self, attr_name):
        res = self._target_codemodel.get(attr_name)
        if res is None:
            res = self._json.get(attr_name)
        if res is None:
            msg = f"'{attr_name}' not in Target codemodel entry or json file"
            raise KeyError(msg)
        return res

    def __str__(self):
        return self.name

    def set_label(self, label):
        self._label = label

        if self._graph is None:
            return

        if self._dep_markers:
            graph_label = label + "\n" + " ".join(self._dep_markers)
        else:
            graph_label = label

        self._graph.set_label(graph_label)

    def add_dep_marker(self, dep_mark):
        self._dep_markers.append(dep_mark)
        self.set_label(self._label)

    def set_marker(self, marker, usage_count):
        self._marker = marker
        self._usage_count = usage_count
        self.set_label(f"@{marker}({usage_count}) {self._label}")

    def get_marker(self):
        return self._marker

    def sources(self):
        return [src["path"] for src in self._json.get("sources", [])]

    def compile_groups(self):
        cmp_info = []
        sources = self.sources()
        for cmp in self._json.get("compileGroups", []):
            info = {
                "sources": [sources[i] for i in cmp["sourceIndexes"]],
                "includes": [i["path"] for i in cmp.get("includes", [])],
                "defines": [i["define"] for i in cmp.get("defines", [])],
            }
            cmp_info.append(info)
        return cmp_info

    def cmake_lists(self):
        return self._json["backtraceGraph"]["files"]

    def project_name(self):
        prj_name = self.project.name
        return prj_name

    def directory_name(self):
        return self.directory.source

    def target_install_paths(self):
        install = self._json.get("install")
        if install is None:
            return None
        prefix = install["prefix"]["path"]
        destinations = [d for d in install["destinations"]]
        return [join(prefix, d["path"]) for d in destinations]

    def find_cmake_define(self):
        bg = self._json["backtraceGraph"]
        def_commands = ("add_executable", "add_library")
        definitions = [
            (i, com) for i, com in enumerate(bg["commands"]) if com in def_commands
        ]
        if not definitions:
            return None

        assert len(definitions) == 1
        def_index, def_com = definitions[0]

        for node in bg["nodes"]:
            if node.get("command") == def_index:
                def_info = node
                break
        def_file = bg["files"][def_info["file"]]
        def_line = def_info["line"]

        return def_com, def_file, def_line

    def get_graph(self):
        if self._graph is not None:
            return self._graph

        t_name = self.name
        t_type = self.type

        # create the node and dependencies
        extra_info = []
        extra_info.append(f"{t_name=}")
        extra_info.append(f"type={t_type}")

        definition = self.find_cmake_define()
        if definition:
            com, fname, line = definition
            extra_info.append(f"{com} @ {fname}:{line}")

        extra_info.append(f"len(depends)={len(self.dependencies)}")
        dep_defs = []
        for dep_model in self.dependencies:
            dep_proj_name = dep_model.project.name
            dep_defs.append(f"{dep_proj_name}: {dep_model.name}")
        extra_info.append("\n".join(["deps:"] + sorted(dep_defs)))

        installs = self.target_install_paths()
        if installs:
            extra_info.append(f"installs:\n{'\n'.join(installs)}")

        compile_groups = self.compile_groups()
        if compile_groups:
            extra_info.append("compile_groups:")
        for cmp in compile_groups:
            extra_info.append("\n".join(["includes:"] + cmp["includes"]))
            extra_info.append("\n".join(["defines:"] + cmp["defines"]))
            extra_info.append("\n".join(["sources:"] + cmp["sources"]))

        target_node = pydot.Node(
            t_name, label=self._label, tooltip="\n".join(extra_info)
        )
        target_node.set("class", "node")

        self._graph = target_node
        self.set_label(self._label)
        return self._graph


class CodemodelConfig:
    def __init__(self, codemodel_dir, cfg):
        self.projects = [Project(pr) for pr in cfg["projects"]]
        self.directories = [Directory(dmodel, codemodel_dir) for dmodel in cfg["directories"]]
        self.targets = [Target(tmodel, codemodel_dir) for tmodel in cfg["targets"]]
        self.config = cfg

        for project in self.projects:
            project.link_up(self)

        for directory in self.directories:
            directory.link_up(self)

        for target in self.targets:
            target.link_up(self)

        self.name = cfg["name"]

        self.root_graph = pydot.Dot(
            f"targetgraph-{self.name}",
            graph_type="digraph",
            bgcolor="white",
            compound=True,
        )


def make_dependence_graph(codemodel: CodemodelConfig, perproject = True):
    # collect target-target dependencies
    dependencies = []
    for target in codemodel.targets:
        project = target.project
        directory = target.directory

        full_project_dependencies = set()
        for dep_target in target.dependencies:
            # if dependencies include all targets of a project
            # then depend on the whole project
            # - add lhead=cluester name
            #dep_target = codemodel.targets[dep_ind]
            dep_proj = codemodel.projects[dep_target.projectIndex]
            dep_proj_id = dep_proj.get_graph().get_name()

            full_dep = dep_proj.full_dependence(target) and len(dep_proj.targetIndexes) > 1

            edge_style = (
                "invis" if dep_proj_id in full_project_dependencies else "dashed"
            )
            logging.debug(
                f"check full deps: {target.name} {dep_proj_id} in {full_project_dependencies}"
            )

            dep_name = dep_target.name
            if (
                perproject
                and full_dep
                and target.projectIndex != dep_target.projectIndex
            ):
                dep_name = dep_proj.get_project_node().get_name()
                # dep_proj_name = dep_proj.get_project_node().get_label()
                # edge_tooltip = f"all targets from\n{dep_proj_name}"

            if target.projectIndex == dep_target.projectIndex:
                # project.get_graph().add_edge(dep_edge)
                graph_for_edge = project.get_graph()
            else:
                # graph.add_edge(dep_edge)
                graph_for_edge = codemodel.root_graph

            dep = DependenceEdge(
                target,
                dep_target,
                graph=graph_for_edge,
                full_dep=(perproject and full_dep),
            )
            dependencies.append(dep)

            logging.debug(
                f"Added node dep: {target.name} {dep_name}"
            )

    return dependencies


class TargetHub:
    def __init__(self, targets_and_hubs):
        # flat set of the targets in targets_and_hubs
        self.targets = set()
        #self.dependants = set()  # TODO: maybe keep track of dependants?

        for t_or_h in targets_and_hubs:
            if isinstance(t_or_h, Target):
                set.targets.add(t_or_h)
            else:
                set.targets.update(t_or_h.targets)


"""
The node_edges dictionary is:
  node: dependency nodes

node can be Target or Project or Directory or TargetHub

dependency nodes = a flat set of targets or a set of nodes?
* It should be nodes, to correctly represent the number of edges.
* But what the Projects and Directories have under them?
They do not have edges. Their graphic layout represents their nested dependencies.
So, let's just leave them unlinked in the edges.
But, link the targets to them based on the flat list of the targets they contain.

On the creation from code model, there are no Hubs, but Projects and Directories are there.

Nodes are never deleted.

And I should perform clustering recursively, in a project or a directory.
So, when I create a hub, it is added to that project or directory.

When dumping a dot graph, I should be able to just recurse through projects and directories.
Create subgraphs on nesting. And dump target and hub nodes, using the edges dictionary for the edges.

When I go up the recursion, I need to "export" inner nodes for the parent project or directory.
I just duplicate all the internal nodes: the individual targets, the projects, the directories, the hubs.
At the end, I will need to clean up unnecessary exports. Which ones are unnecessary?
* Pass-through with one link in and one out.
* And keep the nodes for multiple links in. They might add flexibility to the graph.

So, do I just create all edges from the codemodel from the start?
Or do I nest recursively? And compress along the way?

So, a graph _belongs_ to a project or a directory.
I should created nested graphs and compress them along the way?
When I am done with a sub-graph, I go up, export everything, and compress the parent graph.
"""

class ExportedNode:
    def __init__(self, node):
        self.node = node

class Graph:
    def __init__(self, graph_node):
        assert(isinstance(graph_node, (Project, Directory)))
        assert(graph_node.targets is not None, "link_up was not called")

        self._graph_node = graph_node
        self.targets = graph_node.targets
        self.node_edges = {}
        for trg in self.targets:
            self.node_edges[trg] = trg.dependencies

        self.subgraphs = {Graph(ch) for ch in self.directories}
        if isinstance(graph_node, Project):
            self.subgraphs.update(Graph(ch) for ch in self.projects)

    def compress(self, compression_algorithm = None):
        # nest and compress subgraphs
        # then export their nodes
        # and compress the current graph
        for subgraph in self.subgraphs:
            subgraph.compress(algorithm)

            # export nodes
            for node in subgraph.node_edges:
                exp_node = ExportedNode(node)
                self.node_edges[exp_node] = set(node)

        # compress current graph
        if compression_algorithm is not None:
            compression_algorithm(self.node_edges)

    def get_graph(self):
        # build the pydot graph for the underlying node
        # and also add sub-graphs
        # and the node edges
        graph = self._graph_node.get_graph()
        for subgraph in self.subgraphs:
            graph.add_subgraph(subgraph.get_graph)

        for node, deps in self.node_edges.items():
            graph.add_node(node.get_node())
            for dep in deps:
                # TODO: multi-dispatch edge building
                # also, check no hanging edges?
                edge = pydot.Edge(
                    node.get_name(),
                    dep.get_name(),
                    style="dotted"
                )
                edge.set("class", "edge")
                graph.add_edge(edge)

        return graph
