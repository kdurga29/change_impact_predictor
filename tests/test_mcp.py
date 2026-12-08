"""Exercise the actual stdio MCP transport using the official compatible client."""
import asyncio
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_mcp_stdio_client(tmp_path):
    async def run():
        env = dict(os.environ, CODEPULSE_VECTOR_PATH=str(tmp_path/'mcp-vectors.db'))
        params = StdioServerParameters(command=sys.executable, args=['-m', 'codepulse.mcp_server'], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                listing = await client.list_tools()
                names = {tool.name for tool in listing.tools}
                assert {'impact', 'repository_index', 'source_evidence', 'compare_snapshots', 'dependency_paths', 'recommend_tests', 'verification_policy', 'resolution_report'} <= names
                files = {'a.py': 'def f(): return 1\ndef g(): return f()'}
                for name, arguments in [('repository_index', {'files': files}), ('impact', {'files': files, 'symbol': 'a.f'}),
                                        ('source_evidence', {'files': files, 'question': 'f'}),
                                        ('dependency_paths', {'files': files, 'symbol': 'a.f'}),
                                        ('recommend_tests', {'files': files, 'symbol': 'a.f'}),
                                        ('compare_snapshots', {'before': files, 'after': {'a.py': 'def f(): return 2'}}),
                                        ('verification_policy', {}), ('resolution_report', {'files': files})]:
                    result = await client.call_tool(name, arguments)
                    assert not result.isError, result
                rejected = await client.call_tool('impact', {'files': {'../../secret.py': 'pass'}, 'symbol': 'a.f'})
                assert rejected.isError
                wrong_type = await client.call_tool('impact', {'files': 'not a mapping', 'symbol': 'a.f'})
                assert wrong_type.isError
                missing = await client.call_tool('impact', {'files': files, 'symbol': 'not.a.function'})
                assert missing.isError
                # Rejections must not break the protocol/session for later valid requests.
                recovered = await client.call_tool('impact', {'files': files, 'symbol': 'a.f'})
                assert not recovered.isError
                for tool in listing.tools:
                    assert tool.inputSchema['type'] == 'object'
                if os.getenv('CODEPULSE_VALIDATE_SEMANTIC') == '1':
                    # An explicit semantic integration run must not pass via keyword fallback.
                    import sqlite3
                    assert (tmp_path/'mcp-vectors.db').exists()
                    with sqlite3.connect(tmp_path/'mcp-vectors.db') as db:
                        assert db.execute('SELECT COUNT(*) FROM vectors').fetchone()[0] > 0
    async def bounded():
        await asyncio.wait_for(run(), timeout=180)
    asyncio.run(bounded())
