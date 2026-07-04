#!/usr/bin/env python3
"""Fix GitHub MCP config to use correct package"""
import yaml

cfg = r'C:\Users\1\AppData\Local\hermes\config.yaml'
with open(cfg, 'r', encoding='utf-8') as f:
    c = yaml.safe_load(f)

c['mcp']['servers']['github']['args'] = ['-y', '@fre4x/github']

with open(cfg, 'w', encoding='utf-8') as f:
    yaml.dump(c, f, default_flow_style=False, allow_unicode=True)

print('✅ 修复: 使用 @fre4x/github')
