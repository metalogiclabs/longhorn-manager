#!/usr/bin/env python3
"""No devices, networking, or subprocesses. Return events recorded by the Go fixture."""
import json
import sys
from pathlib import Path
receipt=json.loads(Path("native-rows.json").read_text())
rows={r['Name']:r['FormatCalls'] for r in receipt['observations']}
if '--observe-cases' in sys.argv:
    print(json.dumps({'observed':{k:rows[name] for k,name in json.load(sys.stdin)['inputs'].items()}}))
else:
    print(json.dumps({'case':'new-volume','expected':1,'observed':rows['new-volume']}))
    sys.exit(rows['new-volume']!=1)
