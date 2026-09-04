from collections import deque


# ============================================================
# FUNCTION IMPACT ANALYSIS
# ============================================================

def find_function_impact(
    graph,
    changed_function
):
    """
    Find all functions affected by a changed function.

    The original graph is:

        caller -> callee

    For impact analysis we need:

        changed callee -> callers

    Therefore, a reverse graph is constructed.

    Example:

        A -> B
        C -> B
        D -> C

    If B changes:

        B -> A
        B -> C -> D

    A, C and D are affected.
    """

    # ========================================================
    # BUILD REVERSE GRAPH
    # ========================================================

    reverse_graph = {}

    for caller, callees in graph.items():

        for callee in callees:

            reverse_graph.setdefault(
                callee,
                set()
            ).add(
                caller
            )

    # ========================================================
    # INITIALIZE BFS
    # ========================================================

    affected = set()

    distances = {
        changed_function: 0
    }

    paths = {
        changed_function: [
            changed_function
        ]
    }

    queue = deque([
        changed_function
    ])

    # ========================================================
    # BFS
    # ========================================================

    while queue:

        current = queue.popleft()

        for dependent in reverse_graph.get(
            current,
            set()
        ):

            # Already visited
            if dependent in distances:
                continue

            # Distance from changed function
            distances[dependent] = (
                distances[current] + 1
            )

            # Impact path
            paths[dependent] = (
                paths[current]
                + [dependent]
            )

            # Add to affected set
            affected.add(
                dependent
            )

            # Continue traversal
            queue.append(
                dependent
            )

    return (
        affected,
        distances,
        paths
    )