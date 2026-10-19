"""Use project-local Podman storage; leave the user's other images untouched."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def engine_command(executable):
    version = subprocess.check_output([executable, '--version'], text=True, stderr=subprocess.DEVNULL)
    podman = 'podman' in version.lower()
    if not podman:
        return [executable], False
    return [executable, '--root', str(ROOT / 'experiment/container-store'),
            '--runroot', str(ROOT / 'experiment/container-runroot')], True
