from tree_sitter import Language, Parser
import tree_sitter_javascript as tsjavascript


# Create JavaScript parser
JS_LANGUAGE = Language(tsjavascript.language())
parser = Parser(JS_LANGUAGE)


def parse_code(code):
    tree = parser.parse(code.encode("utf-8"))
    return tree


def print_tree(node, level=0):
    print("  " * level + node.type)

    for child in node.children:
        print_tree(child, level + 1)


if __name__ == "__main__":

    code = """
    import { calculateTotal } from "./payment";

    export function checkout(order) {
        return calculateTotal(order);
    }
    """

    tree = parse_code(code)

    print_tree(tree.root_node)