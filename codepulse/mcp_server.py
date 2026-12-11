"""Read-only MCP tools, run with optional dependencies installed."""
from mcp.server.fastmcp import FastMCP
from codepulse_core.engine import analyze
from codepulse.validation import validate
from codepulse.integrations import retrieve
mcp=FastMCP('CodePulse')
@mcp.tool()
def impact(files:dict[str,str],symbol:str)->dict:
    """Analyze possible impact of changing a Python function; never executes source."""
    validate(files)
    return analyze(files,changed=symbol)
@mcp.tool()
def source_evidence(files:dict[str,str],question:str)->list:
    """Search Python source and return file and line evidence."""
    validate(files)
    try:
        return retrieve(files,question)
    except Exception:
        import logging
        logging.getLogger(__name__).exception('source_evidence_failed')
        raise


@mcp.tool()
def repository_index(files: dict[str, str]) -> dict:
    """Index bounded source text; returns function locations and resolution limits."""
    from codepulse_core.engine import index
    validate(files)
    symbols, graph, warnings, unresolved = index(files)
    return {'functions': [{k: s[k] for k in ('id', 'file', 'line', 'end', 'test')} for s in symbols.values()],
            'dependencies': {k: sorted(v) for k, v in graph.items()}, 'warnings': warnings, 'unresolved': unresolved}


@mcp.tool()
def compare_snapshots(before: dict[str, str], after: dict[str, str]) -> dict:
    """Analyze added, removed and modified functions across supplied snapshots."""
    validate(before)
    validate(after)
    return analyze(after, before=before)


@mcp.tool()
def dependency_paths(files: dict[str, str], symbol: str) -> dict:
    """Trace transitive callers of an indexed function. Does not access filesystem paths."""
    validate(files)
    result = analyze(files, changed=symbol)
    return {'paths': [{'function': n['id'], 'path': n['path']} for n in result['affected']], 'cycles': result['cycles']}


@mcp.tool()
def recommend_tests(files: dict[str, str], symbol: str) -> dict:
    """Return static test recommendations, not actual execution or failure probabilities."""
    validate(files)
    return {'tests': analyze(files, changed=symbol)['tests'], 'execution': 'not performed'}


@mcp.tool()
def verification_policy() -> dict:
    """Describe the read-only MCP policy and availability of the approved API verifier."""
    from codepulse.sandbox import require_validation
    try:
        require_validation()
        available=True
    except RuntimeError:
        available=False
    return {'permitted':False,'application_verifier_available':available,
            'reason':'MCP tools are read-only. Approved candidates can use the attested application verifier.' if available else 'Imported execution awaits sandbox validation.',
            'host_execution':False,'approval_required':True}


@mcp.tool()
def resolution_report(files: dict[str, str]) -> dict:
    """Audit unresolved calls by category, caller, source line and expression; never guesses receiver types."""
    from codepulse_core.engine import index_report
    validate(files)
    return index_report(files)[4]
if __name__=='__main__':
    from codepulse.retrieval import initialize_semantic
    # Windows FAISS may block if its native library is first imported after the
    # MCP loop starts. Initialize that library only; CodeBERT weights stay lazy.
    initialize_semantic(load_encoder=False)
    mcp.run()
