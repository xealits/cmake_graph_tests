"""
Experimenting with graphs of CMake codemodel.
"""

import json
import logging
from glob import glob
from os.path import isfile, isdir, join, getctime
import pydot
from collections import defaultdict
import re
from math import log
import subprocess

from cmake_graph.codemodel import CodemodelConfig, make_codemodel_node_edges, compression_within_cluster, Target, TargetHub, Project, Directory, find_parents_of_edge

logging.basicConfig(level=logging.INFO)

CMAKE_API_CLIENT_NAME = "targetgraph"
CMAKE_API_PATH = ".cmake/api/v1/"
GRAPHVIZ_LAYOUT_DEFAULT = "dot" # "fdp" # "patchwork" # "sfdp" # "fdp" # "neato" # "dot"
GRAPHVIZ_COLOR_FOR_DIRECTORY = "#fcd5ce"
RANKDIR = "LR"
CLUSTER_MARGIN = "10,10"

node_shapes = defaultdict(lambda: "septagon")
node_shapes.update(
    {
        "EXECUTABLE": "egg",
        "STATIC_LIBRARY": "octagon",
        "INTERFACE_LIBRARY": "pentagon",
        "SHARED_LIBRARY": "doubleoctagon",
        "OBJECT_LIBRARY": "hexagon",
        "MODULE_LIBRARY": "tripleoctagon",
        "UTILITY": "note",
    }
)


def get_git_info(path, command_list) -> str | None:
    try:
        result = subprocess.run(
            command_list,
            capture_output=True, text=True, check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        return None


def get_git_head_commit(path) -> str | None:
    return get_git_info(path, ["git", "-C", path, "rev-parse", "HEAD"])


def get_git_origin_url(path) -> str | None:
    cmd = ["git", "-C", path, "remote", "get-url", "origin"]
    return get_git_info(path, cmd)


def cmake_api_setup_query(build_dir: str):
    from os import makedirs

    api_dir = join(build_dir, CMAKE_API_PATH)
    makedirs(api_dir, exist_ok=True)
    api_dir_query = join(api_dir, "query", f"client-{CMAKE_API_CLIENT_NAME}")
    makedirs(api_dir_query, exist_ok=True)
    # touch the query file for codemodel-v2 object
    with open(join(api_dir_query, "codemodel-v2"), "w") as _:
        pass


def cmake_api_get_reply_dir(build_dir: str):
    api_dir_reply = join(build_dir, CMAKE_API_PATH, "reply")
    assert isdir(api_dir_reply)
    return api_dir_reply


def cmake_api_configs(codemodel_fname: str):
    assert isfile(codemodel_fname)
    with open(codemodel_fname, "r") as f:
        codemodel = json.load(f)

    return codemodel["configurations"]


def add_css_class_to_pydot_node(node, class_name):
    current_classes = node.get("class")
    if class_name not in current_classes:
        current_classes += " " + class_name
    node.set("class", current_classes)


def get_node_sources(node, nodes_edges):
    node_sources = set()
    for source_node, targets in nodes_edges.items():
        if node in targets:
            node_sources.add(source_node)
    return node_sources


def walk_hubs_to_targets(node, nodes_edges, dir_target):
    if isinstance(node, Target):
        return {node}

    assert isinstance(node, TargetHub), f"node type is {type(node)}"
    if dir_target:
        next_hop_nodes = set(nodes_edges[node])

    else:
        # TODO: make nodes_edges maintain the other direction of dependencies too
        next_hop_nodes = get_node_sources(node, nodes_edges)

    all_hope_nodes = set()
    for hop_node in next_hop_nodes:
        if not isinstance(hop_node, (Target, TargetHub)): continue
        all_hope_nodes.add(hop_node)
        all_hope_nodes.update(walk_hubs_to_targets(hop_node, nodes_edges, dir_target))

    # add the starting hub node too
    all_hope_nodes.add(node)

    return all_hope_nodes


def walk_hubs_and_return_classes(node, nodes_edges, dir_target):
    hubs_n_targets = walk_hubs_to_targets(node, nodes_edges, dir_target)
    node_classes = set()
    for node in hubs_n_targets:
        class_name = node.name + ("_target" if dir_target else "_source")
        node_classes.add(class_name)
    return node_classes


def count_targets_per_dir(target):
    assert isinstance(target, Target)
    counts = defaultdict(int)
    for trg in target.targets:
        counts[trg.directory] += 1
    return counts


def count_outgoing_deps_in_dir(directory):
    counts_per_dir = {}
    for trg in directory.targets:
        counts_per_dir.update(count_targets_per_dir(trg))
    if directory in counts_per_dir:
        counts_per_dir.pop(directory)
    return counts_per_dir


def cmake_build_config_graph2(
    cfg: dict,
    reply_dir: str,
    skip_types: str = "",
    skip_names: str = "",
    skip_dirs: str = "",
    layout: str = GRAPHVIZ_LAYOUT_DEFAULT,
    rankdir=RANKDIR,
    minlen_factor=1
):
    skip_root_dir = True
    codemodel = CodemodelConfig(reply_dir, cfg, skip_types, skip_names, skip_dirs, skip_root_dir)

    # graph is the {node: {edges}} dictionary
    # for the whole codemodel config
    codemodel_graph = make_codemodel_node_edges(codemodel)

    # compression works in place
    root_projects = [pr for pr in codemodel.projects if pr.is_root()]
    for project in root_projects:
        compression_within_cluster(project, codemodel_graph)

    # add classes for the dependency highlighting
    for node, targets in codemodel_graph.items():
        node_graph = node.get_graph()[0]
        node_class = node.name + "_source"

        for trg in targets:
            trg_all_hubs_n_targets = walk_hubs_to_targets(trg, codemodel_graph, True)
            for t_or_h in trg_all_hubs_n_targets:
                trg_class = t_or_h.name + "_target"
                add_css_class_to_pydot_node(node_graph, trg_class)
                trg_graph = t_or_h.get_graph()[0]
                add_css_class_to_pydot_node(trg_graph, node_class)

        # TODO: figure out how to collapse this duplication
        node_class = node.name + "_target"
        node_sources = get_node_sources(node, codemodel_graph)

        for src in node_sources:
            trg_all_hubs_n_targets = walk_hubs_to_targets(src, codemodel_graph, False)
            for t_or_h in trg_all_hubs_n_targets:
                trg_class = t_or_h.name + "_source"
                add_css_class_to_pydot_node(node_graph, trg_class)
                trg_graph = t_or_h.get_graph()[0]
                add_css_class_to_pydot_node(trg_graph, node_class)

    # dump graphs
    # root graph for the whole config
    print(f"rankdir={rankdir}")
    root_graph = codemodel.root_graph
    #root_graph.set("newrank", "true")
    root_graph.set_layout(layout)
    root_graph.set_rankdir(rankdir)
    # add some space between clusters for edge routing
    #root_graph.set("sep", "+50,50")  # doesn't really do anything
    #root_graph.set("esep", "+50,50")  # does something
    #root_graph.set("esep", "1")  # does something
    #root_graph.set("nodesep", "2")  # default is 0.5
    #root_graph.set("ranksep", "1.0")  # default is 0.5
    # instead, add margins around clusters

    # created pydot nodes and subgraphs
    # and add them under their parents
    for node, deps in codemodel_graph.items():
        parent_node = node.parent

        if parent_node is None:
            assert isinstance(node, Project) and node.is_root()
            parent_graph = root_graph

        else:
            parent_graph, _ = parent_node.get_graph()

        try:
            if isinstance(node, Target):
                node_graph = node.get_graph()[0]
                node_graph.set_shape(node_shapes[node.type])

            if isinstance(node, (Target, TargetHub)):
                parent_graph.add_node(node.get_graph()[0])
                #if isinstance(node, TargetHub):
                #    print(f"{node.hub_name} under {parent_graph.get_name()}")

            elif isinstance(node, Directory) and isinstance(parent_node, Directory):
                # do not nest directories in directories
                # rank them sideways instead
                # and nest them in projects
                parent_graph = node.parent_project.get_graph()[0]
                dir_graph, dir_node = node.get_graph()
                dir_graph.set("margin", CLUSTER_MARGIN)
                parent_graph.add_subgraph(dir_graph)

                _, parent_dir_node = parent_node.get_graph()
                ranking_edge = pydot.Edge(parent_dir_node, dir_node, style="invis")
                #parent_graph.add_edge(ranking_edge)
                #root_graph.add_edge(ranking_edge)

            else:
                assert isinstance(node, (Project, Directory))
                prj_graph = node.get_graph()[0]
                prj_graph.set("margin", CLUSTER_MARGIN)
                parent_graph.add_subgraph(prj_graph)

            for dep in deps:
                edge_style = "dashed"
                constraint = True  # dot ranking thing
                if isinstance(node, TargetHub) or isinstance(dep, TargetHub):
                    edge_style = "dotted"
                    constraint = True # False

                #classes_sources = walk_hubs_and_return_classes(node, codemodel_graph, False)
                #classes_targets = walk_hubs_and_return_classes(dep, codemodel_graph, True)

                nodes_source = walk_hubs_to_targets(node, codemodel_graph, False)
                source_count_targets = 0
                classes_sources = set()
                for anode in nodes_source:
                    class_name = anode.name + "_source"
                    classes_sources.add(class_name)
                    if isinstance(anode, Target):
                        source_count_targets += 1

                nodes_target = walk_hubs_to_targets(dep, codemodel_graph, True)
                target_count_targets = 0
                classes_targets = set()
                for anode in nodes_target:
                    class_name = anode.name + "_target"
                    classes_targets.add(class_name)
                    if isinstance(anode, Target):
                        target_count_targets += 1

                edge_weight = 1 + int(source_count_targets + target_count_targets)
                #edge_weight = 1 + int(log(source_count_targets + target_count_targets, 2))

                source = node.get_graph()[0]
                target = dep.get_graph()[0]
                edge = pydot.Edge(source, target, style=edge_style, constraint=constraint)
                edge.set("weight", str(edge_weight))
                edge.set("class", " ".join(classes_sources | classes_targets))

                #root_graph.add_edge(edge)
                # add edges under its parent cluster according to the nesting list
                # not just root graph
                edge_parents = find_parents_of_edge(node, dep)
                edge_parent_node = edge_parents[-1]
                edge_parent_node.get_graph()[0].add_edge(edge)

                # set edge minlen according to how many clusters it spans
                n_common_parents = len(edge_parents)
                n_uncomon_parents = len(node.graph_nesting_list()) - n_common_parents
                n_uncomon_parents += len(dep.graph_nesting_list()) - n_common_parents
                assert n_uncomon_parents >= 0
                edge.set("minlen", str(1 + n_uncomon_parents * minlen_factor))

        except TypeError:
            print(f"node type = {type(node)}")
            raise

    # let's try ranking directories by the targets inside
    # count outgoing and incoming targets wrt other directories
    # and add an invisible edge with the according weight
    dir_to_dir_counts = {}
    for directory in codemodel_graph:
        if not isinstance(directory, Directory): continue
        counts = count_outgoing_deps_in_dir(directory)
        dir_to_dir_counts[directory] = counts

    dir_ranking_factor = 5
    for directory, counts in dir_to_dir_counts.items():
        continue
        counts = count_outgoing_deps_in_dir(directory)
        dir_graph_node = directory.get_graph()[1]
        for other_dir, count in counts.items():
            opposite_count = dir_to_dir_counts[other_dir].get(directory, 0)
            #print(f"dir {directory.name} to {other_dir.name} count = {count} & opposite {opposite_count}")
            count_diff = count - opposite_count
            if count_diff <= 0: continue

            #parent_node = directory.graph_nesting_list()[-1]
            parent_node = find_parents_of_edge(directory, other_dir)[-1]
            parent_graph = parent_node.get_graph()[0]

            dir_to_dir_dummy_name = f"dummy_{directory.name}_to_{other_dir.name}"
            dummy_node = pydot.Node(dir_to_dir_dummy_name, style="invis", shape="point")
            #parent_graph.add_node(dummy_node)

            ranking_edge1 = pydot.Edge(dir_graph_node, dummy_node, style="invis")
            ranking_edge1.set("weight", str(count * dir_ranking_factor * 1))
            #parent_graph.add_edge(ranking_edge1)

            other_graph = other_dir.get_graph()[1]
            ranking_edge2 = pydot.Edge(dummy_node, other_graph, style="invis")
            ranking_edge2.set("weight", str(count * dir_ranking_factor * 1))
            #parent_graph.add_edge(ranking_edge2)

        # also add edges between the directory node and its targets
        # to push the rank of the target nodes
        # and have some connection between targets and directories
        for trg in directory.targets:
            trg_graph = trg.get_graph()[0]
            ranking_edge = pydot.Edge(dir_graph_node, trg_graph, style="invis")
            ranking_edge.set("weight", dir_ranking_factor)
            #dir_graph_cluster = directory.get_graph()[0]
            #dir_graph_cluster.add_edge(ranking_edge)
            parent_node = directory.graph_nesting_list()[-1]
            parent_graph = parent_node.get_graph()[0]
            #parent_graph.add_edge(ranking_edge)

    return root_graph


def cmake_api_process_reply(reply_dir: str, **kwargs):
    """cmake_api_process_reply(reply_dir: str)

    return graphs for all configurations returned by the codemodel-v2
    """

    # find the latest index
    paths = glob(join(reply_dir, "index*"))
    files = [p for p in paths if isfile(p)]
    index_file = max(files, key=getctime)

    with open(index_file, "r") as f:
        index = json.load(f)

    my_reply = index["reply"][f"client-{CMAKE_API_CLIENT_NAME}"]
    codemodel_fname = my_reply["codemodel-v2"]["jsonFile"]
    full_fpath = join(reply_dir, codemodel_fname)
    assert isfile(full_fpath), f"not a file: {full_fpath}"

    # return target graphs for each config
    all_graphs = []
    for cfg in cmake_api_configs(full_fpath):
        #graph = cmake_build_config_graph(cfg, reply_dir, **kwargs)
        graph = cmake_build_config_graph2(cfg, reply_dir, **kwargs)
        all_graphs.append(graph)

    return all_graphs


def cmake_graph_cli():
    import argparse

    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Graph CMake targets using file-api",
        epilog="""Examples:\ncmake_graph -S . -B build/""",
    )

    parser.add_argument(
        "command",
        type=str,
        choices=["setup", "graph"],
        help="command to execute: setup or graph",
    )
    parser.add_argument(
        "-B", "--build", default="./build/", help="build directory of a CMake project"
    )
    parser.add_argument(
        "-d", "--debug", action="store_true", help="DEBUG level of logging"
    )

    parser.add_argument(
        "--skip-types",
        type=str,
        default="",
        help="skip targets with types which match the regexp",
    )

    parser.add_argument(
        "--skip-names",
        type=str,
        default="",
        help="skip targets with names which match the regexp",
    )

    parser.add_argument(
        "--skip-directories",
        type=str,
        default="",
        help="skip targets from directories that match the regexp",
    )

    parser.add_argument(
        "--layout",
        type=str,
        default=GRAPHVIZ_LAYOUT_DEFAULT,
        help=f"graphviz layout engine ({GRAPHVIZ_LAYOUT_DEFAULT})",
    )

    parser.add_argument(
        "--rankdir",
        type=str,
        default=RANKDIR,
        help="rankdir of the dot graph (LR, TB, BT, RL)",
    )

    parser.add_argument(
        "--minlen-factor",
        type=int,
        default=1,
        help="multiplicator for the minlen slack in cross-cluster edges",
    )

    parser.add_argument(
        "--stylesheet",
        type=str,
        default="./dot.css",
        help="the CSS stylesheet files to embed into SVG",
    )

    args = parser.parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.command == "setup":
        cmake_api_setup_query(args.build)
        return

    assert isdir(args.build)

    # make the graph from the reply
    reply_dir = cmake_api_get_reply_dir(args.build)
    all_cfg_graphs = cmake_api_process_reply(
        reply_dir,
        skip_types=args.skip_types,
        skip_names=args.skip_names,
        skip_dirs=args.skip_directories,
        layout=args.layout,
        rankdir=args.rankdir,
    )

    # add conditions to the graph label
    comline_labels = []
    if args.skip_types or args.skip_names or args.skip_directories:

        if args.skip_types:
            comline_labels.append(f"--skip-types={args.skip_types}")

        if args.skip_names:
            comline_labels.append(f"--skip-names={args.skip_names}")

        if args.skip_directories:
            comline_labels.append(f"--skip-dirs={args.skip_directories}")

    git_hash = get_git_head_commit(args.build)
    if git_hash is not None:
        comline_labels.append(f"Git commit={git_hash}")

    git_origin_url = get_git_origin_url(args.build)
    if git_origin_url is not None:
        comline_labels.append(f"Git remote origin URL={git_origin_url}")

    insert_html_pre = ""
    if isfile(args.stylesheet):
        with open(args.stylesheet, "r") as f:
            insert_html_pre += f"<style>\n{f.read()}\n</style>"
    else:
        logging.warning(f"did not find the stylesheet file {args.stylesheet}")

    insert_html_post = ""
    with open("./highlight.js", "r") as f:
        insert_html_post += f"<script><![CDATA[\n{f.read()}\n]]></script>"

    for graph in all_cfg_graphs:
        original_label = graph.get("label")
        if original_label is None:
            original_label = ""
        else:
            original_label += "\n"

        graph.set("label", original_label + "\n".join(comline_labels))
        graph.write_raw(f"{graph.get_name()}.dot")

        # graph.write_svg(f"{graph.get_name()}.svg")
        svg_text = graph.create_svg().decode("utf-8")
        # insert the style
        if insert_html_pre:
            svg_tag_start = svg_text.find("<svg")
            svg_tag_end = svg_tag_start + svg_text[svg_tag_start:].find(">")
            svg_text = (
                svg_text[: svg_tag_end + 1] + insert_html_pre + svg_text[svg_tag_end + 1 :]
            )

        if insert_html_post:
            svg_end_tag_start = svg_text.find("</svg>")
            svg_text = (
                svg_text[:svg_end_tag_start] + insert_html_post + svg_text[svg_end_tag_start:]
            )

        with open(f"{graph.get_name()}.svg", "w") as f:
            f.write(svg_text)


if __name__ == "__main__":
    cmake_graph_cli()
