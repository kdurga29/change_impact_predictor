from tree_sitter import Language, Parser
import tree_sitter_python as tspython


PYTHON_LANGUAGE = Language(tspython.language())
parser = Parser(PYTHON_LANGUAGE)


def extract_dependencies(code):

    tree = parser.parse(code.encode("utf-8"))

    imports = []
    functions = []
    calls = []

    def walk(node, current_function=None):

        # Function definition
        if node.type == "function_definition":

            function_name = None

            for child in node.children:

                if child.type == "identifier":

                    function_name = child.text.decode("utf-8")
                    break

            if function_name:
                functions.append(function_name)
                current_function = function_name

        # Imports
        if node.type in (
            "import_statement",
            "import_from_statement"
        ):

            imports.append(
                node.text.decode("utf-8")
            )

        # Function calls
        if node.type == "call":

            for child in node.children:

                if child.type == "identifier":

                    calls.append({
                        "function": (
                            current_function
                            if current_function
                            else "__module__"
                        ),
                        "calls": child.text.decode("utf-8")
                    })

        for child in node.children:

            walk(
                child,
                current_function
            )

    walk(tree.root_node)

    return {
        "imports": imports,
        "functions": functions,
        "calls": calls
    }


if __name__ == "__main__":

    code = """
from services.feature_extraction import extract_features

features = extract_features(data)

def inspect_image(image):

    result = extract_features(image)

    return result
"""

    result = extract_dependencies(code)

    print("\nImports:")

    for item in result["imports"]:
        print(" ", item)

    print("\nFunctions:")

    for item in result["functions"]:
        print(" ", item)

    print("\nCalls:")

    for item in result["calls"]:

        print(
            f"  {item['function']} → "
            f"{item['calls']}"
        )