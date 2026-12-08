# MCP interface

Run the official stdio server with the project virtual environment:

```sh
python -m codepulse.mcp_server
```

Configure a compatible MCP client with the absolute virtual-environment interpreter as `command`, `args: ["-m", "codepulse.mcp_server"]` and this project directory as `cwd`. Stdio is a trusted local interface; do not expose it as a public unauthenticated network server. The official Python `ClientSession` integration test performs initialization, tool listing, tool calls and unsafe-path rejection over the actual stdio transport.

Tools are `repository_index`, `impact`, `compare_snapshots`, `source_evidence`, `dependency_paths`, `recommend_tests`, `resolution_report` and `verification_policy`. Schemas are generated from typed tool signatures. Source tools accept bounded `dict[str,str]` maps. Paths are source identifiers; tools cannot read arbitrary host files. `impact` and dependency/test tools require an indexed qualified symbol. Source retrieval returns actual file/line references. `resolution_report` provides per-call unresolved categories and evidence. Results are computed from supplied source; there is no global private-project result lookup or execution tool. `verification_policy` explicitly reports imported execution as disabled. A client can retain returned analysis JSON for subsequent review. The official-client test also verifies invalid argument types, unknown symbols and session recovery after rejection.
