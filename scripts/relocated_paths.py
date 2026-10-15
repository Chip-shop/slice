"""Resolve recorded absolute paths after an experiment input snapshot moves."""
import os
from pathlib import Path


def relocate(value):
    path = os.environ.get('CONSFLOW_PATH_MAP')
    mappings = []
    if path:
        for line in Path(path).read_text().splitlines():
            old, new = line.split('\t')
            mappings.append((old.rstrip('/'), new.rstrip('/')))
    mappings.sort(key=lambda pair: len(pair[0]), reverse=True)

    def visit(item):
        if isinstance(item, str):
            for old, new in mappings:
                if item == old or item.startswith(old + '/'):
                    return new + item[len(old):]
        elif isinstance(item, list):
            return [visit(child) for child in item]
        elif isinstance(item, dict):
            return {key: visit(child) for key, child in item.items()}
        return item

    return visit(value)
