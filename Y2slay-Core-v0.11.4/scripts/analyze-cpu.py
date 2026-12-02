#!/usr/bin/env python3
"""Review a copied Y2slay benchmark directory on a desktop. No device access."""
import argparse
import csv
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'overlay/usr/share/y2slay'))
from cpu_policy import advice


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    try:
        metadata = json.loads((args.run/'info.json').read_text())
        finished = json.loads((args.run/'finished.json').read_text())
        with (args.run/'samples.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        print(json.dumps(advice(metadata, rows, finished), indent=2))
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        parser.exit(2, 'Invalid or incomplete benchmark: '+str(exc)+'\n')

if __name__ == '__main__':
    main()
