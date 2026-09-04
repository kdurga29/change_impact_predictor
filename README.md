````markdown
# Change Impact Predictor

A static code analysis tool that analyzes Python code changes, identifies potentially affected functions, and predicts the risk of a change using function dependency analysis.

## Features

- Detects functions changed in a Git commit
- Parses Python source code using Tree-sitter
- Builds a function-level dependency graph
- Identifies affected functions through reverse dependency analysis
- Uses Breadth-First Search (BFS) for impact propagation
- Calculates LOW, MEDIUM, and HIGH risk levels
- Displays dependency paths and affected functions
- Provides an interactive dependency graph
- Provides change summaries and recommendations
- Analyzes the target repository without modifying it

## How It Works

```text
Git Repository
      ↓
Git Commit Analysis
      ↓
Changed Function Detection
      ↓
Tree-sitter Python Parsing
      ↓
Function Dependency Graph
      ↓
Reverse Dependency Analysis
      ↓
BFS Impact Analysis
      ↓
Risk Scoring
      ↓
FastAPI Backend
      ↓
Next.js Interactive Dashboard
````

## Architecture

```text
┌──────────────────────┐
│   Python Repository  │
│      Git Project     │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│   Git Change         │
│   Detection          │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│    Tree-sitter       │
│    AST Parsing       │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│ Function Dependency  │
│       Graph          │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│   BFS Impact         │
│      Analysis        │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│    Risk Scoring      │
│   LOW/MEDIUM/HIGH    │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│       FastAPI        │
│       Backend        │
└──────────┬───────────┘
           ↓
┌──────────────────────┐
│   Next.js / React    │
│      Dashboard       │
└──────────────────────┘
```

## Technology Stack

### Backend

* Python
* FastAPI
* Tree-sitter

### Frontend

* Next.js
* React
* TypeScript
* Tailwind CSS

### Analysis

* Static Code Analysis
* Abstract Syntax Tree (AST) Parsing
* Function Dependency Graph
* Breadth-First Search (BFS)
* Git Commit Analysis
* Risk Scoring

## Project Structure

```text
change-impact-predictor/
│
├── analyzer/
│   ├── analyze.py
│   ├── function_analyzer.py
│   ├── function_impact.py
│   ├── risk_scorer.py
│   └── ...
│
├── backend/
│   └── main.py
│
├── frontend/
│   ├── app/
│   ├── components/
│   └── ...
│
├── README.md
└── .gitignore
```

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/kdurga29/change_impact_predictor.git
cd change_impact_predictor
```

### 2. Create Python Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\Activate.ps1
```

### 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Frontend Dependencies

```bash
cd frontend
npm install
cd ..
```

## Running the Project

### Start Backend

From the project root:

```bash
uvicorn backend.main:app --reload
```

Backend:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### Start Frontend

Open another terminal:

```bash
cd frontend
npm run dev
```

Frontend:

```text
http://localhost:3000
```

### Run Analyzer Directly

```bash
cd analyzer
python analyze.py
```

## Git Commit Analysis

The system can analyze a specific Git commit and detect changed Python functions.

Example:

```text
Commit: d45b1b2
Changed Functions: 28
Affected Functions: 4
```

The analyzer can inspect the target repository without modifying, checking out, committing, or pushing changes to it.

## Impact Analysis

The dependency graph represents function calls:

```text
Caller → Callee
```

For impact analysis, the relationships are reversed:

```text
Changed Function
       ↑
     Caller
       ↑
Higher-Level Caller
```

BFS is then used to determine the impact distance.

Example:

```text
A → B → C
```

If `C` changes:

```text
C = distance 0
B = distance 1
A = distance 2
```

## Risk Scoring

Risk is calculated using dependency distance and the number of dependent functions.

```text
Distance:
1 → 50 points
2 → 30 points
Other → 10 points
```

```text
Dependents:
10+ → 40 points
5–9 → 30 points
2–4 → 20 points
0–1 → 10 points
```

Risk levels:

```text
Score >= 70 → HIGH
Score >= 40 → MEDIUM
Score < 40  → LOW
```

## Example Dependency Chain

```text
dataset_loader.resolve_dataset_root
              ↓
dataset_loader.load_dataset_manifest
              ↓
dataset_loader.describe_dataset
```

Another example:

```text
prepare_training.build_training_command
              ↓
prepare_training.main
```

## Example Analysis Result

```text
Changed Functions: 28
Affected Functions: 4

High Risk: 0
Medium Risk: 4
Low Risk: 0
```

## API

### Analyze Function

```text
POST /analyze
```

Analyzes the impact of a selected function.

### Analyze Git Commit

```text
POST /analyze-commit
```

Example request:

```json
{
  "repository_path": "C:\\Users\\dmbbs\\change-impact-predictor\\TexVision-AI",
  "commit": "d45b1b2"
}
```

## Use Cases

* Code review
* Refactoring
* Regression analysis
* Understanding unfamiliar codebases
* Software maintenance
* Identifying potentially affected functions before merging changes

## Future Enhancements

* Pull Request analysis
* GitHub integration
* JavaScript and TypeScript support
* Class-level dependency analysis
* Test-case recommendations
* Historical impact analysis
* AI-generated impact explanations

## Project Goal

The goal of Change Impact Predictor is to help developers understand the potential consequences of code changes before they modify or merge a project.

## Author

**Durga**

**Change Impact Predictor**

````

### After pasting

Save the file as:

```text
C:\Users\dmbbs\change-impact-predictor\README.md
````

Your folder should be:

```text
change-impact-predictor
│
├── analyzer
├── backend
├── frontend
├── README.md       ← this file
└── .gitignore
```

Then run:

```powershell
git add .
git commit -m "Initial commit"
git branch -M main
git push -u origin main
```
