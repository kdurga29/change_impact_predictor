from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

from repository.repository_scanner import scan_repository
from parser.python_dependency_extractor import extract_dependencies
from graph.dependency_graph import DependencyGraph
from analysis.import_resolver import build_module_map, resolve_import


def analyze_repository(repository_path):

    graph = DependencyGraph()

    # Build map of Python modules → actual files
    module_map = build_module_map(repository_path)

    # Find repository files
    files = scan_repository(repository_path)

    for file in files:

        if file.suffix != ".py":
            continue

        try:
            code = file.read_text(encoding="utf-8")

            result = extract_dependencies(code)

            source = str(file)

            graph.add_node(source)

            # Resolve imports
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
                f"Could not analyze {file}: {error}"
            )

    return graph


if __name__ == "__main__":

    repository_path = input(
        "Enter repository path: "
    )

    graph = analyze_repository(
        repository_path
    )

    print(
        "\n===== RESOLVED DEPENDENCY GRAPH ====="
    )

    graph.print_graph()