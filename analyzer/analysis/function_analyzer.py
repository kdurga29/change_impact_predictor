from pathlib import Path
import sys
import re


# ============================================================
# PATH SETUP
# ============================================================

ANALYZER_DIR = (
    Path(__file__).resolve().parent.parent
)

if str(ANALYZER_DIR) not in sys.path:
    sys.path.insert(
        0,
        str(ANALYZER_DIR)
    )


# ============================================================
# IMPORTS
# ============================================================

from repository.repository_scanner import (
    scan_repository
)

from parser.python_dependency_extractor import (
    extract_dependencies
)

from graph.function_graph import (
    FunctionGraph
)


# ============================================================
# IMPORT PARSER
# ============================================================

def parse_imports(imports):
    """
    Convert Python import statements into a map.

    Example:

        from services.feature_extraction import extract_features

    becomes:

        extract_features
        ->
        services.feature_extraction.extract_features
    """

    imported_functions = {}

    for statement in imports:

        statement = statement.strip()

        # ----------------------------------------------------
        # from module import function
        # ----------------------------------------------------

        match = re.match(
            r"from\s+([\w\.]+)\s+import\s+(.+)",
            statement,
            re.DOTALL
        )

        if match:

            module = match.group(1)
            names = match.group(2)

            # Remove parentheses from multiline imports
            names = (
                names
                .replace("(", "")
                .replace(")", "")
            )

            for name in names.split(","):

                name = name.strip()

                if not name:
                    continue

                parts = name.split()

                original_name = parts[0]

                # ------------------------------------------------
                # Handle:
                #
                # from x import foo as bar
                # ------------------------------------------------

                if (
                    len(parts) >= 3
                    and parts[1] == "as"
                ):

                    alias = parts[2]

                else:

                    alias = original_name

                imported_functions[alias] = (
                    module,
                    original_name
                )

    return imported_functions


# ============================================================
# MODULE NAME
# ============================================================

def get_module_name(
    repository_path,
    file_path
):
    """
    Convert a Python file path into its
    package-qualified module name.

    Example:

        repository/
            services/
                feature_extraction.py

    becomes:

        services.feature_extraction
    """

    relative_path = Path(
        file_path
    ).resolve().relative_to(
        Path(repository_path).resolve()
    )

    # Remove .py
    relative_path = (
        relative_path.with_suffix("")
    )

    parts = list(
        relative_path.parts
    )

    # Handle __init__.py
    if parts and parts[-1] == "__init__":

        parts = parts[:-1]

    return ".".join(parts)


# ============================================================
# ANALYZE FUNCTIONS
# ============================================================

def analyze_functions(
    repository_path
):

    graph = FunctionGraph()

    files = scan_repository(
        repository_path
    )

    file_results = {}

    # ========================================================
    # STEP 1
    # Analyze every Python file
    # ========================================================

    for file in files:

        if file.suffix != ".py":
            continue

        try:

            code = file.read_text(
                encoding="utf-8"
            )

            result = extract_dependencies(
                code
            )

            file_results[file] = result

        except Exception as error:

            print(
                f"Could not analyze "
                f"{file}: {error}"
            )

    # ========================================================
    # STEP 2
    # Build function ownership map
    # ========================================================

    function_map = {}

    for file, result in file_results.items():

        module_name = get_module_name(
            repository_path,
            file
        )

        for function in result["functions"]:

            full_name = (
                f"{module_name}.{function}"
            )

            function_map[
                (module_name, function)
            ] = full_name

            graph.add_function(
                full_name
            )

    # ========================================================
    # STEP 3
    # Resolve function calls
    # ========================================================

    for file, result in file_results.items():

        module_name = get_module_name(
            repository_path,
            file
        )

        imports = parse_imports(
            result["imports"]
        )

        for call in result["calls"]:

            caller = call["function"]
            callee = call["calls"]

            # ------------------------------------------------
            # IMPORTANT:
            #
            # Ignore module-level calls.
            #
            # "__module__" represents top-level Python code,
            # not an actual function.
            #
            # Example:
            #
            # app.py:
            #
            # features = extract_features(...)
            #
            # This should NOT create:
            #
            # app.__module__
            #       ->
            # extract_features
            # ------------------------------------------------

            if caller == "__module__":
                continue

            if not caller:
                continue

            # ------------------------------------------------
            # Caller
            # ------------------------------------------------

            caller_name = (
                f"{module_name}.{caller}"
            )

            # ------------------------------------------------
            # CASE 1
            # Imported function
            # ------------------------------------------------

            if callee in imports:

                (
                    imported_module,
                    original_name
                ) = imports[callee]

                target_module = (
                    imported_module
                )

                target = function_map.get(
                    (
                        target_module,
                        original_name
                    )
                )

                if target:

                    graph.add_call(
                        caller_name,
                        target
                    )

            # ------------------------------------------------
            # CASE 2
            # Same-file function
            # ------------------------------------------------

            else:

                target = function_map.get(
                    (
                        module_name,
                        callee
                    )
                )

                if target:

                    graph.add_call(
                        caller_name,
                        target
                    )

    return graph


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    repository_path = (
        r"C:\Users\dmbbs"
        r"\change-impact-predictor"
        r"\TexVision-AI"
    )

    graph = analyze_functions(
        repository_path
    )

    print(
        "\n===== RESOLVED FUNCTION GRAPH ====="
    )

    graph.print_graph()