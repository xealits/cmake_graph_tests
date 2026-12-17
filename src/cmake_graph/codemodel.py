import json
import pydot
from os.path import isfile, join
from itertools import combinations
from collections import namedtuple, defaultdict
import logging
import re

DependenceEdge = namedtuple("DependenceEdge", "source to graph full_dep")


def find_common_parents(parents_a, parents_b):
    compare_parents = zip(parents_a, parents_b)
    common_parents = []
    for pr, pr2 in compare_parents:
        if pr is pr2:
            common_parents.append(pr)
        else:
            break
    return tuple(common_parents)


def find_parents_of_edge(node_a, node_b):
    parents_a = node_a.graph_nesting_list()
    parents_b = node_b.graph_nesting_list()
    return find_common_parents(parents_a, parents_b)


def my_groupby(iterable, key_func=None, val_func=None):
    res = defaultdict(list)
    for item in iterable:
        if val_func is None:
            val = item
        else:
            val = val_func(item)

        if key_func is None:
            key = item
        else:
            key = key_func(item)

        res[key].append(val)
    return res


class TargetHub:
    hub_counter = 0

    def __init__(self, sources, targets_and_hubs, parent = None):
        self.sources = set(sources)
        self.targets = set()
        self.all_sources = set()
        self.all_targets = set()
        self.update_targets(targets_and_hubs)
        #self.dependants = set()  # TODO: maybe keep track of dependants?
        self.parent = parent
        self._graph = None

        self.name = f"Hub#{TargetHub.hub_counter}"
        TargetHub.hub_counter += 1

        # gather a flat set of all sources
        for t_or_h in self.sources:
            if isinstance(t_or_h, Target):
                self.all_sources.add(t_or_h)
            else:
                self.all_sources.update(t_or_h.all_targets)

        if parent is None:
            self._find_hub_parent()
        else:
            self.parent = parent
            self.parent.add_hub_node(self)

    def push_hub_parent_up(self):
        assert(not self.parent.is_root())
        new_parent = self.parent.graph_nesting_list()[-1]
        new_parent.add_hub_node(self)
        self.parent.remove_hub_node(self)
        self.parent = new_parent

    def update_all_targets(self):
        for t_or_h in self.targets:
            if isinstance(t_or_h, Target):
                self.all_targets.add(t_or_h)
            else:
                self.all_targets.update(t_or_h.all_targets)

    def update_targets(self, targets_and_hubs):
        self.targets = targets_and_hubs
        # flat set of the targets in targets_and_hubs

        self.update_all_targets()
        # the parent of the hub must not change
        # self._find_hub_parent()

    def add_target(self, target):
        self.targets.add(target)
        self.update_all_targets()

    def add_source(self, source):
        self.sources.add(source)

    def _find_hub_parent(self):
        # also find the common parent
        cur_common_parents = None
        #for t_or_h in frozenset.union(self.targets, self.sources):
        #for t_or_h in frozenset.union(self.sources):
        for t_or_h in frozenset.union(self.targets):
            if cur_common_parents is None:
                cur_common_parents = t_or_h.graph_nesting_list()
                assert(isinstance(cur_common_parents[0], Project))
                continue

            th_parents = t_or_h.graph_nesting_list()
            assert(isinstance(th_parents[0], Project))

            new_common_parents = find_common_parents(cur_common_parents, th_parents)
            # there is at least one common parent - the root project
            assert(len(new_common_parents) > 0)

            #if cur_common_parents[0].get_graph()[0].get_name() == "cluster_CMake":
            #    pnames = [pr.get_graph()[0].get_name() for pr in cur_common_parents]
            #    print(f"{self.name} current common parents:\n{'\n'.join(pnames)}")

            cur_common_parents = new_common_parents

        # there is at least one common parent - the root project
        if len(cur_common_parents) == 0:
            msg = f"compare_parents={list(compare_parents)}"
            raise Exception(msg)

        # hub belongs to the last common project or directory
        hub_parent = cur_common_parents[-1]
        hub_parent.add_hub_node(self)
        self.parent = hub_parent

        #print(f"{self.name} hub_parent: {hub_parent.get_graph()[0].get_name()}")

    # TargetHub does not belong to Codemodel
    # it works purely for graph clustering
    #def parents_list(self):
    #    return self.parent.parents_list() + [self.parent]

    def graph_nesting_list(self):
        return self.parent.graph_nesting_list() + [self.parent]

    def get_graph(self):
        if self._graph is not None:
            return self._graph, self._graph

        targets_names = [f"{trg.get_graph()[0].get_name()} {trg.codemodel_type}" for trg in self.all_targets]
        tooltip_msg = f"targets:\n{'\n'.join(targets_names)}"

        label = f"{self.name}\n"
        label += "set of" + \
            f" {len(self.all_targets)} all_targets" + \
            f" {len(self.all_sources)} all_sources\n" + \
            f"{len(self.targets)} targets\n" + \
            f"{len(self.sources)} sources"

        hub_node = pydot.Node(
            self.name,
            label=label,
            shape="circle",
            tooltip = tooltip_msg
        )
        class_deps = " " + " ".join([dep.name + "_target" for dep in self.all_targets])
        class_deps += " " + " ".join([dep.name + "_source" for dep in self.all_sources])
        hub_node.set("class", "node " + class_deps)
        hub_node.set("id", self.name)

        self._graph = hub_node
        return self._graph, self._graph


class Project:
    codemodel_type = "project"

    def __init__(self, project_codemodel):
        self._codemodel = project_codemodel
        self._graph = None
        self._project_node = None
        self._skip_root_dir = False

        self.projects = None
        self.directories = None
        self.targets = None
        self.all_targets = None
        self.hubs = None
        self.all_hubs = None
        self.parent_project = None
        self.parent = None

    def link_up(self, codemodel_cfg):
        self._skip_root_dir = codemodel_cfg.skip_root_dir

        self.projects = set()
        for ind in self._codemodel.get("childIndexes", []):
            self.projects.add(codemodel_cfg.projects[ind])

        self.directories = set()
        for ind in self._codemodel.get("directoryIndexes", []):
            directory = codemodel_cfg.directories[ind]
            if self._skip_root_dir and directory.is_root():
                continue
            self.directories.add(directory)

        self.targets = set()
        for ind in self._codemodel.get("targetIndexes", []):
            target = codemodel_cfg.filtered_targets_by_index.get(ind)
            if target is not None:
                self.targets.add(target)

        self.hubs = set()
        self.all_hubs = set()

        if not self.is_root():
            self.parent_project = codemodel_cfg.projects[self.parentIndex]
            self.parent = self.parent_project

    def set_all_targets(self):
        if self.all_targets is not None:
            return

        # set all_targets in child nodes
        for project in self.projects:
            project.set_all_targets()

        for directory in self.directories:
            directory.set_all_targets()

        subprj_targets = set.union(set(), *[pr.all_targets for pr in self.projects])
        subdir_targets = set.union(set(), *[dr.all_targets for dr in self.directories])
        self.all_targets = frozenset(set.union(self.targets, subprj_targets, subdir_targets))

    def __getattr__(self, attr_name):
        if attr_name not in self._codemodel:
            msg = f"{attr_name} not in Project codemodel entry"
            raise KeyError(msg)
        return self._codemodel[attr_name]

    def update_targets(self, targets_and_hubs):
        pass

    def is_root(self):
        return self._codemodel.get("parentIndex") is None

    def parents_list(self):
        if self.parent_project is None:
            return []
        return self.parent_project.parents_list() + [self.parent_project]

    def graph_nesting_list(self):
        return self.parents_list()

    def add_hub_node(self, hub: TargetHub):
        self.hubs.add(hub)
        self.all_hubs.add(hub)

    def remove_hub_node(self, hub: TargetHub):
        self.hubs.remove(hub)
        self.all_hubs.remove(hub)

    def full_dependence(self, target):
        return self.targets.issubset(target.targets)

    def get_project_node(self):
        if self._graph is None:
            self.get_graph()
        assert self._project_node is not None
        return self._project_node

    def get_graph(self, layout="dot", bgcolor="white", style="dotted"):
        if self._graph is not None:
            return self._graph, self._project_node

        dir_sources = [dr.source for dr in self.directories]

        tooltip_msg = ""
        tooltip_msg += "\n".join(dir_sources)

        pr_graph = pydot.Cluster(
            #f"cluster_{self.name}",
            self.name,
            label=self.name,
            tooltip=tooltip_msg,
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
        return self._graph, self._project_node


class Directory:
    codemodel_type = "directory"

    def __init__(self, directory_codemodel, reply_dir):
        self._codemodel = directory_codemodel
        self._graph = None
        self._skip_root_dir = False

        json_fpath = join(reply_dir, directory_codemodel["jsonFile"])
        assert isfile(json_fpath)
        with open(json_fpath, "r") as f:
            self._json = json.load(f)

        # self.projects = None # check if a directory can have sub-projects?
        self.directories = None
        self.targets = None
        self.all_targets = None
        self.hubs = None
        self.all_hubs = None
        self.parent_project = None
        self.parent_directory = None
        self.parent = None

    def link_up(self, codemodel_cfg):
        self._skip_root_dir = codemodel_cfg.skip_root_dir
        self._codemodel_cfg = codemodel_cfg

        self.directories = set()
        for ind in self._codemodel.get("childIndexes", []):
            #self.directories.add(codemodel_cfg.directories[ind])
            directory = codemodel_cfg.directories[ind]
            if self._skip_root_dir and directory.is_root():
                continue
            self.directories.add(directory)

        self.targets = set()
        for ind in self._codemodel.get("targetIndexes", []):
            target = codemodel_cfg.filtered_targets_by_index.get(ind)
            if target is not None:
                self.targets.add(target)

        self.hubs = set()
        self.all_hubs = set()

        self.parent_project = codemodel_cfg.projects[self.projectIndex]
        if not self.is_root():
            self.parent_directory = codemodel_cfg.directories[self.parentIndex]

        top_dir = self.is_root() \
            or (self._skip_root_dir and self.parent_directory.is_root()) \
            or (self.parent_project is not self.parent_directory.parent_project)
        if top_dir:
            self.parent = self.parent_project
        else:
            self.parent = self.parent_directory

        #if "KWIML" in self.source:
        #    print(f"KWIML dir: {self.source}", self.is_root(), top_dir,
        #        self.parent.name, self.parent_directory.name, self.parent_project.name,
        #        self.projectIndex,
        #        self.parentIndex)

    def set_all_targets(self):
        if self.all_targets is not None:
            return

        # set all_targets in child nodes
        for directory in self.directories:
            directory.set_all_targets()

        subdir_targets = set.union(set(), *[dr.all_targets for dr in self.directories])
        self.all_targets = frozenset(set.union(self.targets, subdir_targets))

    def __getattr__(self, attr_name):
        if attr_name == "name":
            return self._codemodel["source"]
        if attr_name not in self._codemodel:
            msg = f"'{attr_name}' not in Directory codemodel entry"
            raise KeyError(msg)
        return self._codemodel[attr_name]

    def update_targets(self, targets_and_hubs):
        pass

    def is_root(self):
        return self._codemodel.get("parentIndex") is None

    def parents_list(self):
        parents_list = self.parent.parents_list() + [self.parent]
        assert(isinstance(parents_list[0], Project))

        #if "KWIML" in self.source:
        #    print(f"KWIML dir: {self.source} - parents = {[pr.name for pr in parents_list]}")
        return parents_list

    def graph_nesting_list(self):
        nesting_list = self.parent_project.graph_nesting_list() + [self.parent_project]
        return nesting_list

    def add_hub_node(self, hub: TargetHub):
        self.hubs.add(hub)
        self.all_hubs.add(hub)

    def remove_hub_node(self, hub: TargetHub):
        self.hubs.remove(hub)
        self.all_hubs.remove(hub)

    def full_dependence(self, target):
        return self.targets.issubset(target.targets)

    def get_graph(self, layout="dot"):
        if self._graph is not None:
            return self._graph, self._dir_node

        parents_names = [pr.get_graph()[0].get_name() for pr in self.parents_list()]
        dir_node_name = f"DIRNODE_" + self.name

        tooltip_msg = f"source={self.source} name={self.name}\n"
        tooltip_msg += f"dir_node_name={dir_node_name}\n"
        tooltip_msg += f"parents list:\n{'\n'.join(parents_names)}"
        tooltip_msg += f"\nparent_project={self.parent_project.name}"
        if self.is_root():
            tooltip_msg += f"\nparent_directory={self.parent_directory}"
        else:
            tooltip_msg += f"\nparent_directory={self.parent_directory.name}"

        dir_graph = pydot.Cluster(
            self.name,
            label=f"📁 {self.source}",
            labeljust="l",
            layout=layout,
            style="dotted",
            tooltip=tooltip_msg,
            penwidth=0,
        )
        dir_graph.set("class", "directory")

        # add a dummy invisible node per cluster
        # in the case we need an edge pointing at the whole project
        # like when all targets of the project are used
        dir_node = pydot.Node(
            dir_node_name,
            label=f"DIRNODE_{dir_graph.get_name()}",
            shape="point",
            style="invis",
        )
        dir_graph.add_node(dir_node)
        self._dir_node = dir_node

        self._graph = dir_graph
        return self._graph, self._dir_node


class Target:
    codemodel_type = "target"

    def __init__(self, target_codemodel, reply_dir):
        # codemodel info
        self._target_codemodel = target_codemodel
        self._skip_root_dir = False

        # payload json
        json_fpath = join(reply_dir, target_codemodel["jsonFile"])
        assert isfile(json_fpath)
        with open(json_fpath, "r") as f:
            self._json = json.load(f)

        # the target depends on these
        self.targets = set()
        # and the inverse dependency direction: sources depend on this target
        self.sources = set()
        self.project = None
        self.directory = None
        self.parent = None

    def link_up(self, codemodel_cfg):
        self._skip_root_dir = codemodel_cfg.skip_root_dir

        self.project = codemodel_cfg.projects[self.projectIndex]
        self.directory = codemodel_cfg.directories[self.directoryIndex]
        #filtered_codemodel_targets = {trg for trg in codemodel_cfg.targets if filter_target(trg)}
        filtered_codemodel_targets_by_id = codemodel_cfg.filtered_targets_by_id

        for dep in self._json.get("dependencies", []):
            dep_id = dep["id"]
            if dep_id in filtered_codemodel_targets_by_id:
                trg = filtered_codemodel_targets_by_id[dep_id]
                self.targets.add(trg)
                trg._link_up_source_target(self)

        self._label = self.name
        self._graph = None
        self._marker = None
        self._usage_count = 0
        self._dep_markers = []

        if self._skip_root_dir and self.directory.is_root():
            self.parent = self.project
        else:
            self.parent = self.directory

    def _link_up_source_target(self, source):
        self.sources.add(source)

    def update_targets(self, targets_and_hubs):
        pass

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

    def parents_list(self):
        assert(self.directory is not None)
        return self.parent.parents_list() + [self.parent]

    def graph_nesting_list(self):
        assert(self.directory is not None)
        return self.parent.graph_nesting_list() + [self.parent]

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

    def sources_files(self):
        return [src["path"] for src in self._json.get("sources", [])]

    def compile_groups(self):
        cmp_info = []
        sources_files = self.sources_files()
        for cmp in self._json.get("compileGroups", []):
            info = {
                "sources": [sources_files[i] for i in cmp["sourceIndexes"]],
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
            return self._graph, self._graph

        t_name = self.name
        t_type = self.type

        # create the node and dependencies
        extra_info = []
        extra_info.append(f"{t_name=}")
        extra_info.append(f"type={t_type}")
        extra_info.append(f"parent {self.parent.codemodel_type} {self.parent.name}")

        definition = self.find_cmake_define()
        if definition:
            com, fname, line = definition
            extra_info.append(f"{com} @ {fname}:{line}")

        extra_info.append(f"len(depends)={len(self.targets)}")
        dep_defs = []
        for dep_model in self.targets:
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
        class_deps = " ".join([dep.name + "_target" for dep in self.targets])
        target_node.set("class", "target " + class_deps)
        target_node.set("id", self.name)

        self._graph = target_node
        self.set_label(self._label)
        return self._graph, self._graph


class CodemodelConfig:
    def __init__(self, codemodel_dir, cfg, skip_types="", skip_names="", skip_root_dir = False):
        self.projects = [Project(pr) for pr in cfg["projects"]]
        self.directories = [Directory(dmodel, codemodel_dir) for dmodel in cfg["directories"]]
        self.targets = [Target(tmodel, codemodel_dir) for tmodel in cfg["targets"]]
        self.config = cfg
        self.skip_root_dir = skip_root_dir

        def filter_target(trg):
            t_name = trg.name
            t_type = trg.type

            if skip_types and re.match(skip_types, t_type):
                return False

            if skip_names and re.match(skip_names, t_name):
                return False

            return True

        # codemodel top JSON keeps track of everything by index:
        # projects list their directories and targets as a list of indexes into the targets list etc
        # the target JSONs keep track of "dependencies" by their "id" - not index in the top level targets list
        # and I have just objects
        # after filtering the targets, I need to support both ways to find them:
        # by index and by id
        self.filtered_targets = set()
        self.filtered_targets_by_id = dict()
        self.filtered_targets_by_index = dict()
        for index, trg in enumerate(self.targets):
            if not filter_target(trg): continue
            self.filtered_targets.add(trg)
            self.filtered_targets_by_id[trg.id] = trg
            self.filtered_targets_by_index[index] = trg

        if self.skip_root_dir:
            self.filtered_directories = {dr for dr in self.directories if not dr.is_root()}
        else:
            self.filtered_directories = set(self.directories)
            #self.filtered_directories = self.directories
            #print(f"len filtered_directories = {len(self.filtered_directories)}")

        for project in self.projects:
            project.link_up(self)

        #for directory in self.filtered_directories:
        for directory in self.directories:
            directory.link_up(self)

        #for target in self.filtered_targets:
        for target in self.targets:
            target.link_up(self)

        # set_all_targets recursively goes through all projects and directories
        # it could just start from the root projects
        for project in self.projects:
            project.set_all_targets()
        #for directory in self.directories:
        #    directory.set_all_targets()

        self.name = cfg["name"]

        self.root_graph = pydot.Dot(
            f"targetgraph-{self.name}",
            graph_type="digraph",
            bgcolor="white",
            compound=True,
        )

def make_dependence_graph(codemodel: CodemodelConfig, perproject = True):
    pass

'''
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
            dep_proj_id = dep_proj.get_graph()[0].get_name()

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
                # project.get_graph()[0].add_edge(dep_edge)
                graph_for_edge = project.get_graph()[0]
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
'''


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


def make_codemodel_node_edges(codemodel: CodemodelConfig):
    # set up the node_edges dictionary of the connectivity graph among targets
    # include the cases of full dependence cases on directories and projects

    node_edges = {}
    for target in codemodel.filtered_targets:
        #node_edges[target] = target.dependencies.copy()
        node_edges[target] = target.targets.intersection(codemodel.filtered_targets)

    # skip all the "full directory" and "full project" dependencies
    # the clustering should handle them now
    # add subgraph nodes for the directories and projects
    subgraph_nodes = set()
    for project in codemodel.projects:
        node_edges[project] = set()
        subgraph_nodes.add(project)

    for directory in codemodel.filtered_directories:
        node_edges[directory] = set()
        subgraph_nodes.add(directory)

    ## connect targets to the subgraph nodes
    #for node, deps in node_edges.items():
    #    if not isinstance(node, Target):
    #        continue

    #    # check full dependence of the target on one of subgraphs
    #    # TODO: it is a duplication of the full_dependence methods
    #    for subgraph in subgraph_nodes:
    #        # some directories or even projects can have no targets
    #        if len(subgraph.all_targets) == 0:
    #            continue

    #        if not subgraph.all_targets.issubset(deps):
    #            continue

    #        deps -= subgraph.all_targets
    #        deps.add(subgraph)

    ## connect subgraph nodes to common targets
    #for subgraph in subgraph_nodes:
    #    if len(subgraph.all_targets) > 0:
    #        commons = set.intersection(*[node_edges[tr] for tr in subgraph.all_targets])
    #    else:
    #        # TODO: check, why is there an empty subgraph here?
    #        commons = set()

    #    # add commons to the subgraph deps in node_edges
    #    # and subtract from the targets
    #    node_edges[subgraph] |= commons
    #    for trg in subgraph.all_targets:
    #        node_edges[trg] -= commons

    return node_edges


def brute_force_compression(node_edges, respect_subgraphs = True):
    """
    node_edges: list of (source, target) tuples
    Returns: compressed list of (source, target) tuples
    """
    ## Build outgoing adjacency sets
    #adj = {}
    #for u, v in node_edges:
    #    adj.setdefault(u, set()).add(v)

    #hub_counter = 0

    while True:
        # 1. Generate candidate target subsets via pairwise intersections
        candidates = set()
        active_sources = [u for u, targets in node_edges.items() if len(targets) >= 2]

        for u, v in combinations(active_sources, 2):
            if respect_subgraphs:
                # find edges with the same parents
                node_u_trgs = {(trg, find_parents_of_edge(u, trg)) for trg in node_edges[u]}
                node_v_trgs = {(trg, find_parents_of_edge(v, trg)) for trg in node_edges[v]}
                shared = frozenset(node_u_trgs & node_v_trgs)
                #for trg, parents_tuple in shared:
                #    print(f"{trg.name}")
                #    print(f"{type(parents_tuple)}")
                #    print(f"{[pr.name for pr in parents_tuple]}")
                #    exit(0)

                # group by parents
                shared_per_parents = my_groupby(shared, lambda edge: edge[1], lambda edge: edge[0])
                for parents_tuple, trgs in shared_per_parents.items():
                    if len(trgs) >= 2:
                        #print(f"{[pr.name for pr in parents_tuple]}")
                        ##print(f"{[(trg[0].name, trg[1][0].name) for trg in trgs]}")
                        #print(f"{[trg.name for trg in trgs]}")
                        #exit(0)
                        candidates.add((parents_tuple, frozenset(trgs)))

            else:
                shared = frozenset(node_edges[u] & node_edges[v])
                if len(shared) >= 2:
                    dummy_parents_tuple = tuple()
                    candidates.add((dummy_parents_tuple, shared))

        if not candidates:
            #print("no candidates left")
            break

        #print(f"got candidates: {len(candidates)}")

        # 2. Score each candidate subset by finding all supersets
        best_savings = 0
        best_sources = None
        best_targets = None

        for parents_tuple, target_subset in candidates:
            # Find all nodes that connect to every target in target_subset
            matching_sources = []
            if respect_subgraphs:
                #print(f"target_subste: {len(target_subset)} {target_subset}")
                #exit(0)
                for u in active_sources:
                    node_links_trgs = target_subset.issubset(node_edges[u])
                    if not node_links_trgs:
                        #print(f"not a subset: {len(target_subset)}")
                        #print(f"not a subset: {target_subset} {node_edges[u]}")
                        continue

                    # check that the new node edges have the same parents list
                    node_edges_parents = [find_parents_of_edge(u, trg) for trg in target_subset]
                    #print(f"node_edges_parents: {node_edges_parents}")
                    #print(f"parents_tuple={parents_tuple}")
                    same_parents = all(parents_tuple == pr_tuple for pr_tuple in node_edges_parents)

                    if same_parents:
                        matching_sources.append(u)

            else:
                #print(f"target_subste: {len(target_subset)} {target_subset}")
                #exit(0)
                matching_sources = [
                    u for u in active_sources if target_subset.issubset(node_edges[u])
                ]

            n = len(matching_sources)
            k = len(target_subset)
            savings = (n * k) - (n + k)
            #print(f"savings: n={n} k={k} savings={savings}")

            if savings > best_savings:
                best_savings = savings
                best_sources = matching_sources
                best_targets = target_subset

        # 3. Stop if no compression reduces edge count
        if best_savings <= 0:
            break

        # 4. Create new hub node and rewrite edges
        #hub_name = f"HUB_{hub_counter}"
        #hub_counter += 1
        hub_node = TargetHub(best_sources, best_targets)

        for u in best_sources:
            node_edges[u] -= best_targets
            node_edges[u].add(hub_node)
            u.update_targets(node_edges[u])

        node_edges[hub_node] = set(best_targets)

    ## Flatten back into edge list
    #compressed_edges = [
    #    (u, v) for u, targets in adj.items() for v in targets
    #]
    #return compressed_edges
    #return node_edges
    # compression works in place anyway


def add_hub_node_to_edges(node_edges, hub_node):
    hub_sources = hub_node.sources
    hub_targets = hub_node.targets

    for u in hub_sources:
        node_edges[u] -= hub_targets
        node_edges[u].add(hub_node)
        u.update_targets(node_edges[u])

    node_edges[hub_node] = set(hub_targets)


def compression_within_cluster(cluster, node_edges) -> 'set(TargetHub)':
    """
    cluster: Directory or Project
    node_edges: list of (source, target) tuples
    Returns: updates node_edhes and cluster nodes in-place
    and returns a set of all hubs under the cluster
    """
    assert(isinstance(cluster, (Directory, Project)))

    # compress sub-clusters first
    nested_subclusters_all_hubs = set()
    subclusters = set()
    subclusters |= cluster.directories
    subclusters |= cluster.projects if isinstance(cluster, Project) else set()
    for subcluster in subclusters:
        all_hubs = compression_within_cluster(subcluster, node_edges)
        # Directories are not nested though!
        # only Projects are nested
        if isinstance(cluster, Project):
            nested_subclusters_all_hubs |= all_hubs

    new_hubs = set()

    # cluster compression
    while True:
        # 1. Generate candidate target subsets via pairwise intersections
        # consider only edges where either the source or the target belongs to the cluster
        # TODO: the meaning of all_hubs is different from the all_targets etc here!!!
        # all_hubs means all hubs in the _nested clusters_ i.e. graph view elements
        # which does not include nested directories
        # all_targets means actual CMake dependencies, i.e. including nested directories
        cluster.all_hubs = cluster.hubs | nested_subclusters_all_hubs
        #all_cluster_nodes = cluster.all_targets | cluster.all_hubs | {cluster}
        #consider_cluster_nodes = cluster.all_targets # all_cluster_nodes
        # I want to consider just the targets inside the graph cluster
        # not all the CMake dependencies
        all_cluster_nodes = cluster.targets | cluster.all_hubs | {cluster}
        consider_cluster_nodes = all_cluster_nodes # cluster.targets # all_cluster_nodes
        # TODO: the final graph and clustering are highly order dependent
        # move the {cluster} here to the first position in the union
        # and it will generate a different graph on each run

        #active_sources = [u for u, targets in node_edges.items() if len(targets) >= 2]
        active_sources = []
        for source, targets in node_edges.items():
            if source in consider_cluster_nodes and len(targets) >= 2:
                active_sources.append(source)

            if source not in consider_cluster_nodes:
                targets_in_cluster = targets & consider_cluster_nodes
                if len(targets_in_cluster) >= 2:
                    active_sources.append(source)

        # still, the shared edges are found by common targets
        candidates = set()
        for u, v in combinations(active_sources, 2):
            target_like = False
            if u in consider_cluster_nodes and v in consider_cluster_nodes:
                shared = frozenset(node_edges[u] & node_edges[v])
                target_like = False
            else:
                shared = frozenset(node_edges[u] & node_edges[v] & consider_cluster_nodes)
                target_like = True

            if len(shared) >= 2:
                candidates.add((target_like, shared))

        if not candidates:
            #print("no candidates left")
            break

        #print(f"got candidates: {len(candidates)}")

        # 2. Score each candidate subset by finding all supersets
        best_savings = 0
        best_sources = None
        best_targets = None

        for target_like, target_subset in candidates:
            # Find all nodes that connect to every target in target_subset
            if target_like:
                matching_sources = {
                    u for u in active_sources if target_subset.issubset(node_edges[u])
                }

            else:
                matching_sources = {
                    u for u in consider_cluster_nodes if target_subset.issubset(node_edges[u])
                }

            n = len(matching_sources)
            k = len(target_subset)
            savings = (n * k) - (n + k)
            #print(f"savings: n={n} k={k} savings={savings}")

            if savings > best_savings:
                best_savings = savings
                best_sources = matching_sources
                best_targets = target_subset

        # 3. Stop if no compression reduces edge count
        if best_savings <= 0:
            break

        # 4. Create new hub node and rewrite edges
        # the hub node is created under the given cluster

        #cluster_hub_sources = best_sources - export_sources
        #cluster_hub_targets = best_targets - export_targets
        #hub_name = f"HUB_{hub_counter}"
        #hub_counter += 1
        hub_node = TargetHub(best_sources, best_targets, parent=cluster)
        new_hubs.add(hub_node)
        add_hub_node_to_edges(node_edges, hub_node)

        '''
        # add links between the nodes
        # do not add the link to the hub node yet
        # because add_hub_node has to register it in the graph first
        if len(export_sources) > 0: 
            assert(export_node is not None)
            #hub_node.add_target(export_node)
            export_node.add_source(hub_node)

        if len(export_targets) > 0: 
            assert(export_node is not None)
            #hub_node.add_source(export_node)
            export_node.add_target(hub_node)

        #for u in cluster_hub_sources:
        #    node_edges[u] -= cluster_hub_targets
        #    node_edges[u].add(hub_node)
        #    u.update_targets(node_edges[u])
        #node_edges[hub_node] = set(cluster_hub_targets)
        add_hub_node_to_edges(node_edges, hub_node)
        if export_node is not None:
            add_hub_node_to_edges(node_edges, export_node)

        if len(export_sources) > 0: 
            assert(export_node is not None)
            hub_node.add_target(export_node)
        if len(export_targets) > 0: 
            assert(export_node is not None)
            hub_node.add_source(export_node)
        '''

    ## push hubs out if they do not link only other hubs of the cluster
    #consider_cluster_nodes = cluster.targets # all_cluster_nodes
    #for new_hub in new_hubs:
    #    if node_edges[new_hub] & consider_cluster_nodes:
    #        continue

    #    # push it to parent if the cluster is not root
    #    if cluster.is_root():
    #        continue

    #    new_hub.push_hub_parent_up()

    build_export_hubs = False
    if build_export_hubs and not cluster.is_root():
        for new_hub in new_hubs:
            hub_sources = new_hub.sources
            hub_targets = new_hub.targets

            # if some targets or sources do not belong to the cluster
            # create an "export hub" for them
            export_sources = {src for src in hub_sources if src not in all_cluster_nodes}
            export_targets = {trg for trg in hub_targets if trg not in all_cluster_nodes}
            if len(export_sources) == 0 and len(export_targets) == 0:
                continue
            
            cluster_nesting_parent = cluster.graph_nesting_list()[-1]
            export_node = TargetHub(export_sources, export_targets, parent=cluster_nesting_parent)
            cluster.parent.add_hub_node(export_node)

            # add links between the nodes
            # do not add the link to the hub node yet
            # because add_hub_node has to register it in the graph first
            if len(export_sources) > 0: 
                export_node.add_target(new_hub)

            if len(export_targets) > 0: 
                export_node.add_source(new_hub)

            add_hub_node_to_edges(node_edges, export_node)

    cluster.all_hubs = cluster.hubs | nested_subclusters_all_hubs
    return cluster.all_hubs
