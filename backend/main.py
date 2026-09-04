from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from analyzer.analyze import analyze_change
from analyzer.git.changed_functions import (
    detect_changed_functions,
)


app = FastAPI(
    title="Change Impact Predictor API",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# REQUEST MODELS
# ============================================================

class AnalysisRequest(BaseModel):
    repository_path: str
    changed_function: str


class CommitAnalysisRequest(BaseModel):
    repository_path: str
    commit: str = "HEAD"


# ============================================================
# HOME
# ============================================================

@app.get("/")
def home():

    return {
        "message": "Change Impact Predictor API is running"
    }


# ============================================================
# MANUAL FUNCTION ANALYSIS
# ============================================================

@app.post("/analyze")
def analyze(request: AnalysisRequest):

    try:

        result = analyze_change(
            request.repository_path,
            request.changed_function,
        )

        return result

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error),
        )


# ============================================================
# AUTOMATIC GIT COMMIT ANALYSIS
# ============================================================

@app.post("/analyze-commit")
def analyze_commit(
    request: CommitAnalysisRequest
):

    try:

        changed_functions = (
            detect_changed_functions(
                request.repository_path,
                request.commit
            )
        )

        # ------------------------------------------
        # No changed functions
        # ------------------------------------------

        if not changed_functions:

            return {
                "repository": request.repository_path,
                "changed_functions": [],
                "affected_functions": [],
                "message": (
                    "No changed Python functions "
                    "detected in the latest commit."
                ),
            }

        # ------------------------------------------
        # Analyze every changed function
        # ------------------------------------------

        analyses = []

        for changed in changed_functions:

            result = analyze_change(
                request.repository_path,
                changed["function"],
            )

            analyses.append({
                "changed_file": changed["file"],
                "changed_function": (
                    changed["function"]
                ),
                "start_line": (
                    changed["start_line"]
                ),
                "end_line": (
                    changed["end_line"]
                ),
                "changed_lines": (
                    changed["changed_lines"]
                ),
                "impact": result,
            })

        return {
            "repository": request.repository_path,
            "changed_functions": analyses,
            "message": (
                f"Analyzed "
                f"{len(analyses)} changed function(s)."
            ),
        }

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error),
        )