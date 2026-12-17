# SPDX-License-Identifier: GPL-2.0-or-later
"""Finds a folder on this PC: looks through the drives for a short while, then lets the player choose, paste or drag.

Only folder names are looked at. Nothing is opened, changed, remembered or sent."""
import os
import time
from collections import deque
from pathlib import Path

SECONDS = float(os.environ.get('PD_SECONDS', '20'))
AFTER = 4        # seconds to go on looking for a second one
DEEP = 4
MOST = 9
SKIP = {'windows', 'windows.old', 'programdata', 'appdata', '$recycle.bin', 'system volume information', 'recovery', 'perflogs', 'msocache',
        'winsxs', 'node_modules', '.git', '__pycache__', 'dvdroot_ps4', 'sce_sys'}
HOW = 'Copy and paste its folder address here, OR drag and drop the folder onto this window. Then press Enter.'


def places():
    """Desktop, Downloads and Documents first, then every built-in or USB hard drive (no network drives, no discs)."""
    if 'PD_SEARCH' in os.environ:            # for the tests
        return [Path(p) for p in os.environ['PD_SEARCH'].split('|') if p]
    home, out = Path.home(), []
    for top in (home, home / 'OneDrive'):
        out += [top / name for name in ('Desktop', 'Downloads', 'Documents')]
    try:
        import ctypes
        out += [Path(d) for d in os.listdrives() if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(d)) == 3]
    except (ImportError, OSError, AttributeError):
        out.append(Path(home.anchor))
    return out


def search(test):
    """Folders that pass `test`, the nearest to the top first."""
    end, found, seen = time.monotonic() + SECONDS, [], set()
    waiting = deque((p, 0) for p in places() if p.is_dir())
    while waiting and len(found) < MOST and time.monotonic() < end:
        folder, depth = waiting.popleft()
        key = os.path.normcase(str(folder))
        if key in seen:
            continue
        seen.add(key)
        try:
            if test(folder):
                found.append(folder)
                end = min(end, time.monotonic() + AFTER) if len(found) == 1 else end
                continue
            if depth < DEEP:
                with os.scandir(folder) as entries:
                    waiting.extend((Path(e.path), depth + 1) for e in entries if e.name.casefold() not in SKIP
                                   and e.is_dir(follow_symlinks=False) and not e.is_junction())
        except OSError:
            pass
    return found


def clean(answer):
    """A pasted address as a path: "Copy as path" adds quotes, the Properties window adds invisible marks."""
    return answer.strip().strip('\u202a\u202c\u200e\ufeff').strip().strip('"').strip()


def find(name, sign, test, near, extra=''):
    """Ask for `name`, whose folder has the file `sign` in it. `near` turns an answer into the right folder, or None."""
    print(f'\nLooking for {name} on your drives, this can take up to {SECONDS:.0f} seconds...')
    found = search(test)
    if found:
        print(f'Found {name}:')
        for number, folder in enumerate(found, 1):
            print(f'  {number}. {folder}')
        print('\n' + ('Press Enter to use it.' if len(found) == 1 else 'Press Enter to use number 1, or type another number and press Enter.'))
        print(f'Is it a different one? {HOW}')
    else:
        print(f'\nNot found. Where is {name}? It is the folder with "{sign}" in it.\n{HOW}')
        if extra:
            print(extra)
    print('To stop, close this window.')
    while True:
        answer = clean(input('> '))
        if not answer:
            if found:
                return found[0]
            continue
        if answer.isdecimal() and 1 <= int(answer) <= len(found):
            return found[int(answer) - 1]
        if hit := near(Path(answer), test):
            return hit
        print(f'"{answer}" is not the right folder. It has to have "{sign}" in it.')
