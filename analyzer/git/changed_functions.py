import os
import subprocess
from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_python


# ============================================================
# DEFAULT CONFIGURATION
# ============================================================

DEFAULT_REPOSITORY_PATH = (
    r"C:\Users\dmbbs\change-impact-predictor\TexVision-AI"
)

# Git's empty tree hash
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


# ============================================================
# GIT HELPERS
# ============================================================

def run_git_command(repository_path, args):
    """
    Run a Git command inside the target repository.
    """

    result = subprocess.run(
        ["git"] + args,
        cwd=repository_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=False,
    )

    stdout = result.stdout.decode(
        "utf-8",
        errors="replace"
    )

    stderr = result.stderr.decode(
        "utf-8",
        errors="replace"
    )

    if result.returncode != 0:

        raise RuntimeError(
            f"Git command failed:\n"
            f"git {' '.join(args)}\n\n"
            f"{stderr}"
        )

    return stdout


def commit_exists(repository_path, commit):
    """
    Check whether a commit exists.
    """

    result = subprocess.run(
        [
            "git",
            "cat-file",
            "-e",
            f"{commit}^{{commit}}"
        ],
        cwd=repository_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    return result.returncode == 0


def has_parent(repository_path, commit):
    """
    Check whether the commit has a parent.
    """

    result = subprocess.run(
        [
            "git",
            "rev-list",
            "--parents",
            "-n",
            "1",
            commit
        ],
        cwd=repository_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    parts = result.stdout.strip().split()

    return len(parts) > 1


# ============================================================
# GET SOURCE FROM COMMIT
# ============================================================

def get_file_from_commit(
    repository_path,
    commit,
    file_path
):
    """
    Read the exact version of a file from a Git commit.

    This prevents the analyzer from accidentally reading the
    current working-tree version.
    """

    relative_path = os.path.relpath(
        file_path,
        repository_path
    )

    relative_path = relative_path.replace(
        "\\",
        "/"
    )

    result = subprocess.run(
        [
            "git",
            "show",
            f"{commit}:{relative_path}"
        ],
        cwd=repository_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=False,
    )

    if result.returncode != 0:
        return None

    return result.stdout.decode(
        "utf-8",
        errors="replace"
    )


# ============================================================
# GET GIT DIFF
# ============================================================

def get_git_diff(
    repository_path,
    commit
):
    """
    Get the unified diff for a commit.

    For the initial commit, compare against Git's empty tree.
    For normal commits, compare against the first parent.
    """

    if has_parent(
        repository_path,
        commit
    ):

        parent = run_git_command(
            repository_path,
            [
                "rev-parse",
                f"{commit}^"
            ]
        ).strip()

        diff = run_git_command(
            repository_path,
            [
                "diff",
                "--unified=0",
                parent,
                commit,
                "--",
                "*.py",
            ]
        )

    else:

        diff = run_git_command(
            repository_path,
            [
                "diff",
                "--unified=0",
                EMPTY_TREE,
                commit,
                "--",
                "*.py",
            ]
        )

    return diff


# ============================================================
# GET CHANGED LINES
# ============================================================

def get_changed_lines(
    repository_path,
    commit
):
    """
    Extract changed Python files and their changed line numbers.

    Returns:

    {
        file_path: {
            line_number,
            line_number,
            ...
        }
    }
    """

    diff = get_git_diff(
        repository_path,
        commit
    )

    changed_files = {}

    current_file = None

    for line in diff.splitlines():

        # ----------------------------------------------------
        # Detect changed file
        # ----------------------------------------------------

        if line.startswith("+++ b/"):

            relative_path = line[6:].strip()

            current_file = os.path.join(
                repository_path,
                relative_path.replace(
                    "/",
                    os.sep
                )
            )

            changed_files.setdefault(
                current_file,
                set()
            )

            continue

        # Deleted files
        if line.startswith("+++ /dev/null"):

            current_file = None

            continue

        # ----------------------------------------------------
        # Detect changed line range
        # ----------------------------------------------------

        if line.startswith("@@") and current_file:

            try:

                # Example:
                # @@ -10,2 +20,5 @@

                section = (
                    line.split("@@")[1]
                    .strip()
                )

                new_section = (
                    section.split()[1]
                )

                # Remove '+'
                new_section = (
                    new_section[1:]
                )

                if "," in new_section:

                    start, count = (
                        new_section.split(",")
                    )

                    start = int(start)
                    count = int(count)

                else:

                    start = int(new_section)
                    count = 1

                for line_number in range(
                    start,
                    start + count
                ):

                    changed_files[
                        current_file
                    ].add(line_number)

            except Exception:

                continue

    return changed_files


# ============================================================
# TREE-SITTER
# ============================================================

PY_LANGUAGE = Language(
    tree_sitter_python.language()
)


def create_parser():

    parser = Parser(
        PY_LANGUAGE
    )

    return parser


# ============================================================
# FUNCTION EXTRACTION
# ============================================================

def get_function_boundaries(
    source_code,
    module_name
):
    """
    Parse Python source and return function boundaries.
    """

    parser = create_parser()

    source_bytes = source_code.encode(
        "utf-8",
        errors="replace"
    )

    tree = parser.parse(
        source_bytes
    )

    functions = []

    def walk(node):

        if node.type == "function_definition":

            name_node = (
                node.child_by_field_name(
                    "name"
                )
            )

            if name_node:

                function_name = (
                    source_bytes[
                        name_node.start_byte:
                        name_node.end_byte
                    ]
                    .decode(
                        "utf-8",
                        errors="replace"
                    )
                    .strip()
                )

                start_line = (
                    node.start_point[0] + 1
                )

                end_line = (
                    node.end_point[0] + 1
                )

                functions.append(
                    {
                        "name": (
                            f"{module_name}."
                            f"{function_name}"
                        ),
                        "start_line": start_line,
                        "end_line": end_line,
                    }
                )

        for child in node.children:

            walk(child)

    walk(tree.root_node)

    return functions


# ============================================================
# MODULE NAME
# ============================================================

def get_module_name(
    repository_path,
    file_path
):

    relative_path = os.path.relpath(
        file_path,
        repository_path
    )

    relative_path = Path(
        relative_path
    )

    parts = list(
        relative_path
        .with_suffix("")
        .parts
    )

    return ".".join(parts)


# ============================================================
# DETECT CHANGED FUNCTIONS
# ============================================================

def detect_changed_functions(
    repository_path=None,
    commit="HEAD"
):
    """
    Detect Python functions changed in a Git commit.

    Parameters
    ----------
    repository_path : str
        Path to the repository being analyzed.

    commit : str
        Git commit hash, branch, tag, or HEAD.

    Returns
    -------
    list
        List of changed functions.
    """

    # --------------------------------------------------------
    # Use default repository if none is supplied
    # --------------------------------------------------------

    if repository_path is None:

        repository_path = (
            DEFAULT_REPOSITORY_PATH
        )

    repository_path = os.path.abspath(
        repository_path
    )

    # --------------------------------------------------------
    # Validate repository
    # --------------------------------------------------------

    if not os.path.isdir(
        repository_path
    ):

        raise ValueError(
            "Repository path does not exist:\n"
            f"{repository_path}"
        )

    # --------------------------------------------------------
    # Validate Git repository
    # --------------------------------------------------------

    git_path = os.path.join(
        repository_path,
        ".git"
    )

    if not os.path.exists(git_path):

        raise ValueError(
            "The supplied path is not a Git repository:\n"
            f"{repository_path}"
        )

    # --------------------------------------------------------
    # Validate commit
    # --------------------------------------------------------

    if not commit_exists(
        repository_path,
        commit
    ):

        raise ValueError(
            f"Commit does not exist: {commit}"
        )

    # --------------------------------------------------------
    # Get changed lines
    # --------------------------------------------------------

    changed_lines = get_changed_lines(
        repository_path,
        commit
    )

    results = []

    # --------------------------------------------------------
    # Process every changed file
    # --------------------------------------------------------

    for file_path, lines in (
        changed_lines.items()
    ):

        # Only Python files
        if not file_path.endswith(".py"):
            continue

        # ----------------------------------------------------
        # Read source FROM THE COMMIT
        # ----------------------------------------------------

        source_code = (
            get_file_from_commit(
                repository_path,
                commit,
                file_path
            )
        )

        if source_code is None:
            continue

        # ----------------------------------------------------
        # Get module name
        # ----------------------------------------------------

        module_name = (
            get_module_name(
                repository_path,
                file_path
            )
        )

        # ----------------------------------------------------
        # Extract functions
        # ----------------------------------------------------

        functions = (
            get_function_boundaries(
                source_code,
                module_name
            )
        )

        # ----------------------------------------------------
        # Match changed lines to functions
        # ----------------------------------------------------

        for function in functions:

            function_lines = set(
                range(
                    function["start_line"],
                    function["end_line"] + 1
                )
            )

            intersection = (
                function_lines
                & lines
            )

            if intersection:

                results.append(
                    {
                        "file": file_path,
                        "function": (
                            function["name"]
                        ),
                        "start_line": (
                            function["start_line"]
                        ),
                        "end_line": (
                            function["end_line"]
                        ),
                        "changed_lines": (
                            sorted(
                                intersection
                            )
                        ),
                    }
                )

    return results


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    repository = (
        DEFAULT_REPOSITORY_PATH
    )

    commit = "d45b1b2"

    print()
    print("=" * 40)
    print("       CHANGED FUNCTIONS")
    print("=" * 40)
    print()

    print(
        f"Repository: {repository}"
    )

    print(
        f"Commit: {commit}"
    )

    print()

    try:

        results = (
            detect_changed_functions(
                repository,
                commit
            )
        )

        if not results:

            print(
                "No changed Python functions found."
            )

        else:

            for item in results:

                print(
                    f"File: {item['file']}"
                )

                print(
                    f"Function: "
                    f"{item['function']}"
                )

                print(
                    f"Function lines: "
                    f"{item['start_line']}-"
                    f"{item['end_line']}"
                )

                print(
                    f"Changed lines: "
                    f"{item['changed_lines']}"
                )

                print("-" * 40)

    except Exception as error:

        print()
        print("ERROR:")
        print(error)