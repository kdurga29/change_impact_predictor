from tree_sitter import Language, Parser
import tree_sitter_javascript as tsjavascript


JS_LANGUAGE = Language(tsjavascript.language())
parser = Parser(JS_LANGUAGE)


def extract_dependencies(code):
    tree = parser.parse(code.encode("utf-8"))

    imports = []
    functions = []
    calls = []

    def walk(node):

        # Import statements
        if node.type == "import_statement":
            for child in node.children:
                if child.type == "string":
                    imports.append(child.text.decode("utf-8").strip('"\''))
        
        # Function declarations
        elif node.type == "function_declaration":
            for child in node.children:
                if child.type == "identifier":
                    functions.append(child.text.decode("utf-8"))

        # Function calls
        elif node.type == "call_expression":
            for child in node.children:
                if child.type == "identifier":
                    calls.append(child.text.decode("utf-8"))

        for child in node.children:
            walk(child)

    walk(tree.root_node)

    return {
        "imports": imports,
        "functions": functions,
        "calls": calls
    }


if __name__ == "__main__":

    code = """
    import { calculateTotal } from "./payment";

    export function checkout(order) {
        return calculateTotal(order);
    }
    """

    result = extract_dependencies(code)

    print("Imports:", result["imports"])
    print("Functions:", result["functions"])
    print("Calls:", result["calls"])