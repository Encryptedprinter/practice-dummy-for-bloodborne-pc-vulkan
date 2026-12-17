PRACTICE DUMMY for Bloodborne PC Vulkan   v1.0
==============================================

A Huntsman in the Hunter's Dream who lets you hit him. 999,999 HP, silent, never fights back, can always be parried.


INSTALL
  1. Unpack this folder.
  2. Close the game, if it is open.
  3. Run "Make Practice Dummy.cmd".
     It looks for Bloodborne PC Vulkan by itself and shows you what it found: press Enter. If it finds nothing, or the
     wrong one, copy and paste the folder's address, or drag and drop the folder onto the window.
  4. Start the game and play offline.

He stands in the ring of white flowers.

SWITCH HIM OFF, OR REMOVE HIM
  Quit the game. In the launcher, under Mods, switch off "Practice Dummy". Then you can also delete his folder in "mods".

PLEASE DON'T SHARE THE FINISHED "mods\Practice Dummy" FOLDER
  It is made from your own game and contains game data. Share this download instead: it has no game files in it.


THE GAME CLOSES A FEW SECONDS AFTER IT STARTS, OR HE ISN'T THERE, AND YOU ALSO HAVE BBPORT?
  Without a settings file of its own, this port uses bbport's settings: its patches, its mods folder and its saves. To give it
  its own, make a text file called "launcher-win.json" beside "Launcher.exe" with this one line in it:
      { "mods_enabled": true }
  After that it keeps its own saves in its "user" folder, so your bbport saves no longer show up there.

IF SOMETHING IS ODD
  - It looks at folder names on your drives to find Bloodborne PC Vulkan and your game, for about 20
    seconds each. Nothing is opened, kept or sent.
  - You need your own Bloodborne, unpacked, with the 1.09 update.
  - Offline only: switch him off for online play.
  - Another mod for game parameters or the Dream can clash with him. The tool tells you which one.
  - "Windows protected your PC": More info, Run anyway. Everything that does the work is plain text in "files".
    "files\python" is the official Python 3.12.10 from python.org; nothing gets installed.

ABOUT
  Idea, design and play-testing: Carver. Code and text written by an AI (Claude, by Anthropic) at Carver's direction.
  quit_menu.py: file-format code from bbport. Licence: GPL-2.0-or-later.
  Made for Bloodborne PC Vulkan v1.3.0 by lapothecary (https://github.com/lapothecary/bloodborne-pc-vulkan). Not an official
  release of that project, and not affiliated with it, bbport, FromSoftware or Sony.
