#!/usr/bin/env python3
"""Update GitHub token in Hermes config"""
import yaml

cfg = r'C:\Users\1\AppData\Local\hermes\config.yaml'
with open(cfg, 'r', encoding='utf-8') as f:
    c = yaml.safe_load(f)

c['mcp']['servers']['github']['env']['GITHUB_TOKEN'] = 'YOUR_TOKEN_HERE'

with open(cfg, 'w', encoding='utf-8') as f:
    yaml.dump(c, f, default_flow_style=False, allow_unicode=True)

print('✅ Token已更新')
