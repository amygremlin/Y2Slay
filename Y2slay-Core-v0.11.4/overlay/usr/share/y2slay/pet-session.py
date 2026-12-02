#!/usr/bin/env python3
"""Exclusive foreground handoff to an explicitly installed, trusted pet port."""
import fcntl
import os
import subprocess
import sys
from pathlib import Path


def launch(root):
    root = Path(root).resolve()
    marker = root / 'ENABLE-POKEMON-PET.txt'
    app = root / 'PokemonPet'
    entry = app / 'launch.sh'
    if (not marker.is_file() or marker.is_symlink() or app.is_symlink()
            or not app.is_dir() or entry.is_symlink() or not entry.is_file()):
        return 2
    # Separate lock from save files. Never interpret any save data as executable.
    lock_path = root / '.pokemon-pet.lock'
    with os.fdopen(os.open(str(lock_path), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 3
        env = dict(os.environ)
        for key in ('Y2SLAY_IPC', 'Y2SLAY_KEEP_MEDIA', 'Y2SLAY_MEDIA_COMMANDS', 'Y2SLAY_AUDIO_WORKER'):
            env.pop(key, None)
        env['Y2SLAY_PET_ROOT'] = str(app)
        env['Y2SLAY_CORE_ROOT'] = str(root)
        env['Y2SLAY_PET_DISPLAY'] = '320x240'
        # The installed adapter selects its own runtime and preserves the game's save format.
        return subprocess.call(['/bin/sh', str(entry)], cwd=str(app), env=env)


def main(argv):
    if len(argv) != 2:
        return 2
    root = Path(argv[1])
    try:
        rc = launch(root)
    except (OSError, ValueError) as exc:
        print('PET_LAUNCH_FAILED:', exc, file=sys.stderr)
        rc = 1
    if rc:
        try:
            import tempfile
            fd, temp = tempfile.mkstemp(prefix='.pet-result-', dir=str(root))
            with os.fdopen(fd, 'w') as f:
                f.write('failed\n')
            os.replace(temp, str(root / 'pet-result.txt'))
        except OSError:
            pass
    return rc if 0 <= rc <= 255 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
