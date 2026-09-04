class FunctionGraph:

    def __init__(self):
        self.graph = {}

    def add_function(self, function):
        if function not in self.graph:
            self.graph[function] = set()

    def add_call(self, caller, callee):

        self.add_function(caller)
        self.add_function(callee)

        self.graph[caller].add(callee)

    def get_calls(self, function):
        return self.graph.get(function, set())

    def print_graph(self):

        for caller, callees in self.graph.items():

            print(f"\n{caller}")

            for callee in callees:
                print(f"  └──> {callee}")


if __name__ == "__main__":

    graph = FunctionGraph()

    graph.add_call(
        "app.inspect_image",
        "feature_extraction.extract_features"
    )

    graph.add_call(
        "feature_extraction.extract_features",
        "model.predict"
    )

    graph.print_graph()