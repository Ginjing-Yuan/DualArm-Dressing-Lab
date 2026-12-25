"""Invoke the project's mesh/IK/CAD reviewers with outputs confined to curve6."""
from pathlib import Path
import importlib.util
import sys

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    'curve6_audits', ROOT.parent / 'predict6' / 'audit.py')
auditor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auditor)
auditor.ROOT = ROOT

if __name__ == '__main__':
    if '--' not in sys.argv or not auditor.IN_BLENDER:
        raise SystemExit('This script is run by motion.py inside Blender')
    code = sys.argv[sys.argv.index('--')+1]
    if len(code) != 1 or code not in 'ABCDEF':
        raise ValueError(code)
    auditor.mesh(code)
    auditor.cad(code)
