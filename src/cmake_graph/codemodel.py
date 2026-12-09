import json
import pydot
from os.path import isfile, join
from collections import namedtuple
import logging

Dependence = namedtuple("Dependence", "source to graph full_dep")


class Project:
    def __init__(self, project_codemodel):
        self._project_codemodel = project_codemodel
        self._graph = None
        self._project_node = None

    def link_up(self, codemodel_config):
        #self._codemodel = codemodel
        self.directories = codemodel_config.directories

    def __getattr__(self, attr_name):
        return self._project_codemodel[attr_name]

    def is_root(self):
        return self._project_codemodel.get("parentIndex") is None

    def full_dependence(self, target):
        deps = target.dependency_indexes()
        return all(ind in deps for ind in self.targetIndexes)

    def get_project_node(self):
        if self._graph is None:
            self._graph = self.get_graph()
        assert self._project_node is not None
        return self._project_node

    def get_graph(self, layout="dot", bgcolor="white", style="dotted"):
        if self._graph is not None:
            return self._graph

        #pr_name = self.name()
        dir_sources = []
        for i in self.directoryIndexes:
            dir_sources.append(self.directories[i].source)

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
        self._directory_codemodel = directory_codemodel
        self._graph = None
        self.targets = set()

        json_fpath = join(reply_dir, directory_codemodel["jsonFile"])
        assert isfile(json_fpath)
        with open(json_fpath, "r") as f:
            self._json = json.load(f)

    def link_up(self, codemodel_config):
        #self._codemodel = codemodel
        pass

    def __getattr__(self, attr_name):
        return self._directory_codemodel[attr_name]

    def reg_target(self, target):
        self.targets.add(target)

    def full_dependence(self, target):
        deps = target.dependency_indexes()
        return all(ind in deps for ind in self.targetIndexes)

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

    def link_up(self, codemodel_config):
        #self._codemodel = codemodel
        #self.project = codemodel["projects"][self.projectIndex]
        #self.directory = codemodel["directories"][self.directoryIndex]
        # substitute the json with real Project and Directory references
        self.project = codemodel_config.projects[self.projectIndex]
        self.directory = codemodel_config.directories[self.directoryIndex]
        self.targets = codemodel_config.targets

        self._label = self.name
        self._graph = None
        self._marker = None
        self._usage_count = 0
        self._dep_markers = []

        # inverse dependency direction
        self.dependant_targets = set()
        self.dependency_targets = set()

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

    def dependency_ids(self):
        return [dep["id"] for dep in self._json.get("dependencies", [])]

    def depends_on_ids(self, dep_ids):
        all_deps = self.dependency_ids()
        return all(dep in all_deps for dep in dep_ids)

    def dependency_indexes(self):
        inds = []
        dep_ids = self.dependency_ids()
        for i, t_model in enumerate(self.targets):
            if t_model.id in dep_ids:
                inds.append(i)
        return inds

    def reg_dependant(self, target):
        self.dependant_targets.add(target)

    def reg_dependency(self, target):
        self.dependency_targets.add(target)

    def project_name(self):
        prj_name = self.project.name
        return prj_name

    def directory_name(self):
        return self.directory.source

    def __getattr__(self, attr_name):
        res = self._target_codemodel.get(attr_name)
        if res is None:
            res = self._json.get(attr_name)
        if res is None:
            msg = f"'{attr_name}' not in Target codemodel entry or json file"
            raise KeyError(msg)
        return res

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

        extra_info.append(f"len(depends)={len(self.dependency_ids())}")
        dep_defs = []
        for dep_ind in self.dependency_indexes():
            dep_model = self.targets[dep_ind]
            #dep_proj_ind = dep_model["projectIndex"]
            #dep_proj_name = self._codemodel["projects"][dep_proj_ind]["name"]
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
    def __init__(self, codemodel_dir, cfg, perproject=True):
        self.projects = [Project(pr) for pr in cfg["projects"]]
        self.directories = [Directory(dmodel, codemodel_dir) for dmodel in cfg["directories"]]
        self.targets = [Target(tmodel, codemodel_dir) for tmodel in cfg["targets"]]
        self.config = cfg

        self.name = cfg["name"]

        self.root_graph = pydot.Dot(
            f"targetgraph-{self.name}",
            graph_type="digraph",
            bgcolor="white",
            compound=True,
        )

        for project in self.projects:
            project.link_up(self)

        for directory in self.directories:
            directory.link_up(self)

        for target in self.targets:
            target.link_up(self)

        # collect target-target dependencies
        self.dependencies = []
        for target in self.targets:
            #project = self.projects[target.projectIndex]
            #directory = self.directories[target.directoryIndex]
            #directory.reg_target(target)
            project = target.project
            directory = target.directory

            full_project_dependencies = set()
            for dep_ind in target.dependency_indexes():
                # if dependencies include all targets of a project
                # then depend on the whole project
                # - add lhead=cluester name
                dep_target = self.targets[dep_ind]
                dep_proj = self.projects[dep_target.projectIndex]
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
                    graph_for_edge = self.root_graph

                dep = Dependence(
                    target,
                    dep_target,
                    graph=graph_for_edge,
                    full_dep=(perproject and full_dep),
                )
                self.dependencies.append(dep)

                # inverse dependence direction:
                dep_target.reg_dependant(target)
                target.reg_dependency(dep_target)

                logging.debug(
                    f"Added node dep: {target.name} {dep_name} : {target.dependency_indexes()} - {dep_proj.targetIndexes}"
                )

        pass
