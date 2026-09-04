from collections import deque


def find_impact(graph, changed_node):

    # Build reverse graph
    reverse_graph = {}

    for source, targets in graph.items():

        for target in targets:

            if target not in reverse_graph:
                reverse_graph[target] = set()

            reverse_graph[target].add(source)

    # BFS
    affected = set()

    queue = deque([changed_node])

    while queue:

        current = queue.popleft()

        if current in affected:
            continue

        affected.add(current)

        for dependent in reverse_graph.get(current, set()):
            queue.append(dependent)

    affected.remove(changed_node)

    return affected


if __name__ == "__main__":

    graph = {
        "A": {"B"},
        "B": {"C"},
        "C": {"D"},
        "X": {"Y"}
    }

    changed = "D"

    result = find_impact(graph, changed)

    print("Changed:", changed)

    print("\nPotentially affected:")

    for item in result:
        print(" →", item)