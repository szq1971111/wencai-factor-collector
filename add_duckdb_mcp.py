#!/usr/bin/env python3
"""Add DuckDB MCP to Hermes config"""
import yaml

cfg = r'C:\Users\1\AppData\Local\hermes\config.yaml'
with open(cfg, 'r', encoding='utf-8') as f:
    c = yaml.safe_load(f)

c['mcp']['servers']['duckdb'] = {
    'command': 'npx',
    'args': ['-y', '@seed-ship/duckdb-mcp-native'],
    'enabled': True,
    'tools': 'all',
    'env': {
        'DUCKDB_MEMORY': '4GB',
        'DUCKDB_THREADS': '4',
        'MCP_SECURITY_MODE': 'development',
    }
}

with open(cfg, 'w', encoding='utf-8') as f:
    yaml.dump(c, f, default_flow_style=False, allow_unicode=True)

print('✅ DuckDB MCP added')
