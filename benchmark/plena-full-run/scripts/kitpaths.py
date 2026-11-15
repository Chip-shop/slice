"""Paths shared by the Python scripts; the same defaults as scripts/env.sh."""
import os
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
SUITE = os.environ.get('SUITE', 'plena')
if SUITE not in ('plena', 'coral'):
    raise SystemExit('SUITE must be plena or coral')
WS = Path(os.environ.get('WORKSPACE', KIT / 'work'))
RUN = Path(os.environ.get('KIT_RUN', WS / SUITE))
PROPS = Path(os.environ.get('PROPS', KIT / ('properties.csv' if SUITE == 'plena' else 'coral/properties.csv')))
EXPECTED = Path(os.environ.get('EXPECTED', KIT / ('expected-results.csv' if SUITE == 'plena' else 'coral/expected-results.csv')))
BUILD = Path(os.environ.get('VEVAL_BUILD', WS / 'tool/build'))
LIMIT = float(os.environ.get('LIMIT_S', '3600'))
MEMORY = int(os.environ.get('MEMORY_BYTES', '120000000000'))
