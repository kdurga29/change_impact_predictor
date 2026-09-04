from pathlib import Path
import sys
from collections import deque

# Allow imports from analyzer folder
sys.path.append(
    str(Path(__file__).resolve().parent.parent)
)

from repository.repository_scanner import scan_repository
from parser.python_dependency_extractor import extract_dependencies
from graph.dependency_graph import DependencyGraph
from analysis.import_resolver import (
    build_module_map,
    resolve_import
)
from analysis.risk_scorer import calculate_risk


def build_repository_graph(repository_path):

    graph = DependencyGraph()

    # Build Python module → actual file mapping
    module_map = build_module_map(repository_path)

    # Scan repository
    files = scan_repository(repository_path)

    for file in files:

        if file.suffix != ".py":
            continue

        try:

            code = file.read_text(
                encoding="utf-8"
            )

            result = extract_dependencies(code)

            source = str(file)

            graph.add_node(source)

            # Resolve imports to actual files
            for imported_module in result["imports"]:

                target = resolve_import(
                    imported_module,
                    module_map
                )

                if target:

                    graph.add_dependency(
                        source,
                        str(target)
                    )

        except Exception as error:

            print(
                f"Error reading {file}: {error}"
            )

    return graph


def calculate_distances(graph, start_node):

    """
    Find the shortest dependency distance
    from the changed file to every other file.
    """

    distances = {
        start_node: 0
    }

    queue = deque([start_node])

    while queue:

        current = queue.popleft()

        current_distance = distances[current]

        for dependency in graph.get(current, set()):

            if dependency not in distances:

                distances[dependency] = (
                    current_distance + 1
                )

                queue.append(dependency)

    return distances


def find_affected_files(graph, changed_file):

    """
    Find files that depend on the changed file.

    This uses the reverse dependency graph.
    """

    reverse_graph = {}

    for source, targets in graph.items():

        for target in targets:

            if target not in reverse_graph:
                reverse_graph[target] = set()

            reverse_graph[target].add(source)

    affected = set()

    queue = deque([changed_file])

    distances = {
        changed_file: 0
    }

    while queue:

        current = queue.popleft()

        current_distance = distances[current]

        for dependent in reverse_graph.get(
            current,
            set()
        ):

            if dependent not in affected:

                affected.add(dependent)

                distances[dependent] = (
                    current_distance + 1
                )

                queue.append(dependent)

    return affected, distances

def find_impact_paths(graph, changed_file):

    reverse_graph = {}

    for source, targets in graph.items():

        for target in targets:

            if target not in reverse_graph:
                reverse_graph[target] = set()

            reverse_graph[target].add(source)

    paths = {
        changed_file: [changed_file]
    }

    queue = deque([changed_file])

    while queue:

        current = queue.popleft()

        for dependent in reverse_graph.get(
            current,
            set()
        ):

            if dependent not in paths:

                paths[dependent] = (
                    paths[current] + [dependent]
                )

                queue.append(dependent)

    return paths


if __name__ == "__main__":

    # ==========================================
    # Repository
    # ==========================================

    repository_path = (
        r"C:\Users\dmbbs\change-impact-predictor"
        r"\TexVision-AI"
    )

    # ==========================================
    # Build dependency graph
    # ==========================================

    graph = build_repository_graph(
        repository_path
    )

    # ==========================================
    # File being changed
    # ==========================================

    changed_file = str(
        Path(repository_path)
        / "services"
        / "feature_extraction.py"
    )

    # ==========================================
    # Find affected files
    # ==========================================

    affected, distances = find_affected_files(
        graph.graph,
        changed_file
    )

    paths = find_impact_paths(
    graph.graph,
    changed_file
    )

    # ==========================================
    # Display results
    # ==========================================

    print("\n================================")
    print("     CHANGE IMPACT ANALYSIS")
    print("================================")

    print("\nChanged file:")
    print(changed_file)

    print("\nPotentially affected files:")

    if not affected:

        print("\n  No dependent files found.")

    else:

        # Sort by distance
        affected = sorted(
            affected,
            key=lambda file: distances[file]
        )

        for file in affected:

            distance = distances[file]

            # Number of files that depend on this file
            dependent_count = len(
                graph.graph.get(
                    file,
                    set()
                )
            )

            risk = calculate_risk(
                distance,
                dependent_count
            )

            print("\n--------------------------------")
            print(file)
            print("--------------------------------")

            print(
                "  Distance:",
                distance
            )

            print(
                "  Dependents:",
                dependent_count
            )

            print(
                "  Risk:",
                risk["level"]
            )

            print(
                "  Score:",
                risk["score"]
            )

            print("  Path:")

            for index, node in enumerate(paths[file]):

                if index > 0:
                    print("       ↓")

                print("    ", node)