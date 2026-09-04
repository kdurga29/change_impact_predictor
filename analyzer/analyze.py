from pathlib import Path
import sys


# ============================================================
# PATH SETUP
# ============================================================

ANALYZER_DIR = Path(__file__).resolve().parent

if str(ANALYZER_DIR) not in sys.path:

    sys.path.insert(
        0,
        str(ANALYZER_DIR)
    )


# ============================================================
# IMPORTS
# ============================================================

from analysis.function_analyzer import (
    analyze_functions
)

from analysis.function_impact import (
    find_function_impact
)

from analysis.risk_scorer import (
    calculate_risk
)


# ============================================================
# COUNT DEPENDENTS
# ============================================================

def count_dependents(
    graph,
    function
):
    """
    Count the number of functions that directly
    depend on / call the given function.

    Graph structure:

        caller -> callee

    Example:

        A -> B
        C -> B
        D -> C

    For B:

        dependents = A, C
        count = 2

    For C:

        dependents = D
        count = 1
    """

    dependent_functions = set()

    for caller, callees in graph.items():

        if function in callees:

            dependent_functions.add(
                caller
            )

    return len(
        dependent_functions
    )


# ============================================================
# ANALYZE CHANGE
# ============================================================

def analyze_change(
    repository_path,
    changed_function
):
    """
    Analyze the impact of changing a function.
    """

    # ========================================================
    # BUILD FUNCTION GRAPH
    # ========================================================

    graph = analyze_functions(
        repository_path
    )

    # ========================================================
    # FIND AFFECTED FUNCTIONS
    # ========================================================

    (
        affected,
        distances,
        paths
    ) = find_function_impact(
        graph.graph,
        changed_function
    )

    results = []

    # ========================================================
    # ANALYZE EACH AFFECTED FUNCTION
    # ========================================================

    for function in sorted(
        affected,
        key=lambda x: (
            distances[x],
            x
        )
    ):

        distance = distances[
            function
        ]

        # ====================================================
        # COUNT ACTUAL DEPENDENTS
        # ====================================================

        dependent_count = count_dependents(
            graph.graph,
            function
        )

        # ====================================================
        # CALCULATE RISK
        # ====================================================

        risk = calculate_risk(
            distance,
            dependent_count
        )

        # ====================================================
        # EXPLANATION
        # ====================================================

        if distance == 1:

            reason = (
                "Directly depends on the changed function."
            )

        elif distance == 2:

            reason = (
                "Indirectly depends on the changed function "
                "through one intermediate function."
            )

        else:

            reason = (
                f"Indirect dependency "
                f"({distance} hops from the changed function)."
            )

        # ====================================================
        # STORE RESULT
        # ====================================================

        results.append({

            "function": function,

            "distance": distance,

            "dependents": dependent_count,

            "risk": risk["level"],

            "score": risk["score"],

            "reason": reason,

            "path": paths[function]

        })

    # ========================================================
    # FINAL RESULT
    # ========================================================

    return {

        "repository": repository_path,

        "changed_function": changed_function,

        "affected_count": len(
            results
        ),

        "affected_functions": results

    }


# ============================================================
# STANDALONE TEST
# ============================================================

if __name__ == "__main__":

    # --------------------------------------------------------
    # TARGET REPOSITORY
    # --------------------------------------------------------

    repository_path = (
        r"C:\Users\dmbbs"
        r"\change-impact-predictor"
        r"\TexVision-AI"
    )

    # --------------------------------------------------------
    # IMPORTANT:
    #
    # Use the COMPLETE package-qualified function name.
    #
    # WRONG:
    #
    # feature_extraction.extract_features
    #
    # CORRECT:
    #
    # services.feature_extraction.extract_features
    # --------------------------------------------------------

    changed_function = (
        "services.feature_extraction.extract_features"
    )

    # --------------------------------------------------------
    # RUN ANALYSIS
    # --------------------------------------------------------

    result = analyze_change(
        repository_path,
        changed_function
    )

    # --------------------------------------------------------
    # PRINT RESULT
    # --------------------------------------------------------

    print(
        "\nCHANGE IMPACT RESULT\n"
    )

    print(
        result
    )