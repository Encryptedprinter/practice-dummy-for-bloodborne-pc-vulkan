# SPDX-License-Identifier: GPL-2.0-or-later
"""Practice Dummy for Bloodborne PC Vulkan: makes the mod folder from the player's OWN game files.

Reads five files of the game, writes <Bloodborne PC Vulkan>\\mods\\Practice Dummy, changes nothing else: not the game, not
the port, not your saves. Nothing is downloaded or sent. The finished mod folder holds game data: it is for this PC only."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'scripts'))
sys.dont_write_bytecode = True
NAME = 'Practice Dummy'
PROGRAM = os.environ.get('PD_PROGRAM', 'Launcher.exe')        # PD_PROGRAM: for the tests
OFF = '.disabled'        # the launcher's switch renames a mod's folder
NOTE = 'DO NOT SHARE this folder.txt'
NOTE_TEXT = ('This folder was made on this PC from your own copy of Bloodborne, so it contains game data.\r\n'
             'Please do not upload it or send it to anyone. Share the download link of the mod instead:\r\n'
             'everyone makes their own folder from their own game.\r\n\r\n'
             'To remove the Practice Dummy, switch him off in the launcher, under Mods, and delete this folder.\r\n')
SHARED = ('dvdroot_ps4/param/gameparam/gameparam.parambnd.dcx', 'dvdroot_ps4/map/mapstudio/m21_00_00_00.msb.dcx',
          'dvdroot_ps4/event/m21_00_00_00.emevd.dcx')
OWN = ('dvdroot_ps4/chr/c2633.anibnd.dcx', 'dvdroot_ps4/action/script/c2633.hks')
NEEDED = SHARED + ('dvdroot_ps4/chr/c2630.anibnd.dcx', 'dvdroot_ps4/action/script/c2630.hks')
QUIET = os.environ.get('PD_NOPAUSE') == '1'


class Stop(Exception):
    """A reason to stop, told to the player as it is."""


def ask(name, sign, test, extra=''):
    if QUIET:
        raise Stop(f'(test run) Where is {name}?')
    import finder
    return finder.find(name, sign, test, near, extra)


def is_launcher(folder):
    """The port's folder. bbport has a Bloodborne.exe too, but not this launcher."""
    return (folder / 'Launcher.exe').is_file() and (folder / 'bin' / 'Bloodborne.exe').is_file() and (folder / 'launcher').is_dir()


def is_game(folder):
    return (folder / 'eboot.bin').is_file() and (folder / 'dvdroot_ps4').is_dir()


def is_game_to_use(folder):
    """For the search: the game itself, not an update or a launcher's merged copy beside it."""
    return is_game(folder) and not folder.name.casefold().endswith(('-update', '-patch', '-mods')) and not folder.name.startswith('mod-game-')


def near(path, test):
    """`path` itself, the folder of a dragged file, or one folder further in."""
    if path.is_file():
        path = path.parent
    if path.is_dir():
        for folder in [path] + sorted(p for p in path.iterdir() if p.is_dir()):
            try:
                if test(folder):
                    return folder
            except OSError:
                pass
    return None


def programs():
    """The programs that are running right now (full paths). "Limited information" needs no administrator rights."""
    out = []
    try:
        import ctypes
        from ctypes import wintypes
        kernel, psapi = ctypes.WinDLL('kernel32'), ctypes.WinDLL('psapi')
        kernel.OpenProcess.restype = wintypes.HANDLE
        ids, size = (wintypes.DWORD * 8192)(), wintypes.DWORD()
        if not psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(size)):
            return out
        for pid in ids[:size.value // 4]:
            handle = kernel.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                continue
            name, length = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
            found = kernel.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, name, ctypes.byref(length))
            kernel.CloseHandle(wintypes.HANDLE(handle))
            if found:
                out.append(Path(name.value))
    except (ImportError, OSError, AttributeError):
        pass
    return out


def open_launcher():
    """The folder of a Bloodborne PC Vulkan launcher that is open right now."""
    return next((p.parent for p in programs() if p.name.casefold() == PROGRAM.casefold() and is_launcher(p.parent)), None)


def game_is_running(launcher):
    for path in programs():
        try:
            if path.name.casefold() == 'bloodborne.exe' and path.parent.samefile(launcher / 'bin'):
                return True
        except OSError:
            pass
    return False


def find_launcher():
    for folder in [HERE.parent, *list(HERE.parents)[1:6]]:
        if is_launcher(folder):
            return folder
    if len(sys.argv) > 1 and (hit := near(Path(sys.argv[1]), is_launcher)):
        return hit
    if folder := open_launcher():
        return folder
    return ask('Bloodborne PC Vulkan', 'Launcher.exe', is_launcher, 'Or open Bloodborne PC Vulkan, close this window and run this again: then it is found by itself.')


def settings(launcher):
    """(values of bbport.ini, values of the settings file the port will read, whether that one belongs to another program)."""
    ini, saved, borrowed = {}, {}, False
    try:
        for line in (launcher / 'bbport.ini').read_text(encoding='utf-8-sig', errors='replace').splitlines():
            key, sign, value = line.partition('=')
            if sign and not line.lstrip().startswith('#'):
                ini[key.strip()] = value.strip()
    except OSError:
        pass
    other = Path(os.environ.get('APPDATA', '')) / 'bbport-launcher' / 'settings.json' if os.environ.get('APPDATA') else None
    for place in (launcher / 'launcher-win.json', other):
        try:
            if place and place.is_file():
                values = json.loads(place.read_text(encoding='utf-8-sig'))
                if isinstance(values, dict):
                    saved, borrowed = values, place == other
                    break
        except (OSError, ValueError):
            pass
    return ini, saved, borrowed


def find_game(launcher, ini, saved):
    """The game folder the port uses: its settings first, then the places where it looks by itself."""
    for value in (ini.get('game_dir'), saved.get('game_dir')):
        if isinstance(value, str) and value.strip() and is_game(Path(value)):
            return Path(value)
    known = ('CUSA03173', 'CUSA00900', 'CUSA00207', 'CUSA01363', 'game')
    for root in [launcher, *list(launcher.parents)[:3]]:
        for folder in [root / n for n in known] + [root / 'Bloodborne' / n for n in known]:
            if is_game(folder):
                return folder
    return ask('your game', 'eboot.bin', is_game_to_use)


def update_of(game):
    """A game update kept beside the game: <game>-UPDATE, else <game>-patch."""
    for end in ('-UPDATE', '-patch'):
        folder = game.parent / (game.name + end)
        if folder.is_dir():
            return folder
    return None


def build(game, target):
    import practice_dummy
    with tempfile.TemporaryDirectory(prefix='practice-dummy-') as tmp:
        stage, out = Path(tmp) / 'game', Path(tmp) / NAME
        update = update_of(game)
        for name in NEEDED:
            source = next((root / name for root in (update, game) if root and (root / name).is_file()), None)
            if source is None:
                raise Stop(f'Your game folder has no {name}.\nThe dummy needs a complete, unpacked Bloodborne with the 1.09 update.')
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, stage / name)
        if update:
            print(f'Game update found: {update.name}')
        sys.argv = ['practice_dummy.py', str(stage), '--out', str(out)]
        try:
            practice_dummy.main()
        except Exception as why:
            raise Stop(f'The dummy could not be made from your game files ({type(why).__name__}: {why}).\n'
                       'He needs unmodified Bloodborne 1.09 files. Is a mod copied into the game folder itself?') from why
        (out / NOTE).write_bytes(NOTE_TEXT.encode())
        olds = [f for f in (target, target.with_name(NAME + OFF)) if f.exists()]
        known = {Path(NOTE)} | {Path(n) for n in SHARED + OWN}
        for old in olds:
            extra = [p for p in old.rglob('*') if p.is_file() and p.relative_to(old) not in known]
            if extra:
                raise Stop(f'There is already a "{old.name}" folder with other files in it:\n{extra[0]}\nMove it away and run this again.')
        for old in olds:
            shutil.rmtree(old)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(out, target)


def clashes(mods):
    """Other switched-on mods that bring one of the same game files, whatever way their folder is laid out."""
    tails = [tuple(n.removeprefix('dvdroot_ps4/').split('/')) for n in SHARED]
    out = []
    for folder in sorted(p for p in mods.iterdir() if p.is_dir() and p.name != NAME and not p.name.endswith(OFF)) if mods.is_dir() else ():
        files = (tuple(x.casefold() for x in p.relative_to(mods).parts) for p in folder.rglob('*') if p.is_file())
        if any(parts[-len(t):] == t for parts in files for t in tails):
            out.append(folder.name)
    return out


def main():
    launcher = find_launcher()
    print(f'Bloodborne PC Vulkan: {launcher}')
    if game_is_running(launcher):
        raise Stop('The game is running. Quit it and run this again.')
    ini, saved, borrowed = settings(launcher)
    game = find_game(launcher, ini, saved)
    print(f'Game:                 {game}')
    print('Making the dummy from your game files, this takes a few seconds...\n')
    mods = launcher / 'mods'
    build(game, mods / NAME)
    print('\nDONE. He is switched on.\n\n'
          'Start the game and play offline. He stands in the Hunter\'s Dream, in the ring of white flowers.\n'
          f'To switch him off or on: in the launcher, under Mods, "{NAME}". Do that with the game closed.')
    if saved.get('mods_enabled') is False:
        print('\nNOTE: mods are switched off in your settings ("mods_enabled": false), so he will not show up until you change that.')
    if others := clashes(mods):
        print('\nNOTE: these mods change the same game files: ' + ', '.join(others) +
              '\nSwitch them off while you use the dummy.')
    if borrowed and any(saved.get(k) for k in ('mods_dir', 'patches_dir', 'user_dir')):
        print('\nNOTE: this port has no settings file of its own, so it uses the folders set in your other launcher, bbport:')
        for key, what in (('mods_dir', 'mods'), ('patches_dir', 'patches'), ('user_dir', 'saves')):
            if saved.get(key):
                print(f'  {what}: {saved[key]}')
        if saved.get('mods_dir'):
            print('The dummy is in the port\'s own mods folder, so he will not show up like this.')
        print('The readme tells you how to give the port its own settings.')


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')
    try:
        main()
    except Stop as why:
        print(f'\nNOT DONE. {why}')
        sys.exit(1)
    except PermissionError as why:
        print(f'\nNOT DONE. Windows does not allow writing here: {why.filename}\nIs the port inside Program Files? Move it to a folder of your own, or close the program that uses the file.')
        sys.exit(1)
    except (EOFError, KeyboardInterrupt):
        sys.exit(1)
