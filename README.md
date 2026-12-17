# Practice Dummy for Bloodborne PC Vulkan

A Huntsman in Bloodborne's Hunter's Dream who lets you hit him. For [Bloodborne PC Vulkan](https://github.com/lapothecary/bloodborne-pc-vulkan) by lapothecary, switched on and off on its launcher's Mods page.

**[Download the zip](https://github.com/Encryptedprinter/practice-dummy-for-bloodborne-pc-vulkan/releases/download/v1.0/Practice-Dummy-for-Bloodborne-PC-Vulkan-v1.0.zip)**

- 999,999 HP, no echoes, no drops
- Never attacks, never walks off, never flinches
- Can always be parried, to practise gunshots and visceral attacks
- Silent, and every other Huntsman in the game is unchanged

## Install

1. Unpack the zip.
2. Close the game, if it is open.
3. Run `Make Practice Dummy.cmd`. It looks for Bloodborne PC Vulkan by itself and shows you what it found: press Enter. If it finds nothing, or the wrong one, copy and paste the folder's address, or drag and drop the folder onto the window.
4. Start the game and play offline.

He stands in the ring of white flowers. To switch him off, quit the game and use his switch under **Mods** in the launcher.

## Do you also have bbport?

Without a settings file of its own, this port uses bbport's settings: its patches, its mods folder and its saves. Then the game may close a few seconds after it starts, or the dummy isn't there. To give the port its own settings, make a text file called `launcher-win.json` beside `Launcher.exe` with this one line in it:

```
{ "mods_enabled": true }
```

After that it keeps its own saves in its `user` folder, so your bbport saves no longer show up there.

## Please share this link, not the finished folder

This download has no game files in it. The tool makes the dummy on your PC, from your own Bloodborne 1.09, so the finished `mods\Practice Dummy` folder does contain game data.

## Good to know

- It looks at folder names on your drives to find Bloodborne PC Vulkan and your game, for about 20 seconds each. Nothing is opened, kept or sent.
- You need the game unpacked, with the 1.09 update.
- Offline only: switch him off for online play.
- Another mod for game parameters or for the Dream can clash with him. The tool tells you which one.
- Windows may say "Windows protected your PC": "More info", "Run anyway". Everything that does the work is plain text you can read first. `files\python` is the official Python 3.12.10 from python.org, so nothing gets installed.
- Your game files, saves and the port itself are not changed, and nothing is downloaded or sent.

Other launchers: [bbport](https://github.com/Encryptedprinter/bbport-practice-dummy), [Lantern Engine](https://github.com/Encryptedprinter/practice-dummy-for-lantern-engine), [BBLauncher](https://github.com/Encryptedprinter/practice-dummy-for-bblauncher).

## How it was made

Idea, design and play-testing: Carver, on Bloodborne PC Vulkan v1.3.0. The code and this page were written by an AI (Claude, by Anthropic) at Carver's direction. The file-format code in `quit_menu.py` comes from [bbport](https://github.com/Supermedo/bloodborne_pc).

Not an official release of Bloodborne PC Vulkan, and not affiliated with it, bbport, FromSoftware or Sony. Licence: GPL-2.0-or-later (Python: its own licence, in `files\python`).
