class DependencyGraph:

    def __init__(self):
        self.graph = {}

    def add_node(self, node):
        if node not in self.graph:
            self.graph[node] = set()

    def add_dependency(self, source, target):
        self.add_node(source)
        self.add_node(target)

        self.graph[source].add(target)

    def get_dependencies(self, node):
        return self.graph.get(node, set())

    def get_all_nodes(self):
        return self.graph.keys()

    def print_graph(self):

        for source, targets in self.graph.items():

            print(f"\n{source}")

            for target in targets:
                print(f"  └──> {target}")


if __name__ == "__main__":

    graph = DependencyGraph()

    graph.add_dependency("app.py", "services/inference.py")
    graph.add_dependency("app.py", "services/dataset_loader.py")
    graph.add_dependency(
        "services/inference.py",
        "services/model_loader.py"
    )

    graph.print_graph()