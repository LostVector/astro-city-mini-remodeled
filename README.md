<h1 align="center">Astro City Mini - Remodeled</h1>

<p align="center"><b>Virtua Fighter 2 and Daytona USA on the original SEGA Astro City Mini: they join the cabinet's
own menu from a USB stick, and run on its screen, controls and speaker with no PC attached.</b></p>

<p align="center">
  <a href="https://github.com/LostVector/astro-city-mini-remodeled/releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/LostVector/astro-city-mini-remodeled?include_prereleases&label=release"></a>
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-blue"></a>
  <img alt="Runs on the Astro City Mini; Setup runs on Windows" src="https://img.shields.io/badge/runs%20on-Astro%20City%20Mini-informational">
  <img alt="Setup: Windows" src="https://img.shields.io/badge/setup-Windows%2010%20%7C%2011-informational">
</p>

<p align="center">
  <a href="https://github.com/LostVector/astro-city-mini-remodeled/releases/tag/acm-setup-v0.1.0-alpha">Download Setup</a> ·
  <a href="tools/acm/owner-setup/OWNER-GUIDE.md">Owner guide</a> ·
  <a href="#what-it-does-simply-put">What it does</a> ·
  <a href="#what-you-need">What you need</a> ·
  <a href="#built-on-virtua-fighter-2-recomp">Built on VF2 Recomp</a>
</p>

<p align="center">
  <img src="docs/acm/stock-menu.png" alt="The Astro City Mini's own menu with Virtua Fighter 2 selected and Daytona USA below it" width="640">
  <br><sub>The Mini's own menu, with Virtua Fighter 2 and Daytona USA added. Captured from the Mini's screen.</sub>
</p>

> [!IMPORTANT]
> No game files are included: no ROMs and nothing made from them. You supply your own MAME dumps of the games, and
> Setup builds them on your PC. An unofficial fan project, not made, approved or supported by SEGA, and not
> affiliated with it. Astro City Mini, Virtua Fighter 2 and Daytona USA are SEGA's.

## What it does, simply put

- **Two games join the Mini's menu.** Put the USB stick in the Mini's 2P port and turn it on: after a short
  "Starting from USB..." message you get the usual menu, with Virtua Fighter 2 and Daytona USA added to the list.
  Each has its own artwork, made from real gameplay. Pick one like any other game.
- **Without the stick, nothing changes.** Turn the Mini on without the stick and the factory menu starts, exactly
  as before. The new games and their saves live on the stick, not inside the Mini.
- **A setup app does the hard part.** A Windows app walks you through it one page at a time, with Back and Next
  buttons. It checks your files and tells you when to move the stick or plug in the cable. You don't need to know
  Linux, flashing or command lines.
- **It backs up your Mini first.** Before changing anything, Setup copies the Mini's built-in software to your PC
  and checks the copy. **Restore factory** puts it back later, in one session.
- **You bring your own games.** You supply your own MAME ROM files (`vf2.zip`, `daytona.zip`). Setup checks every
  file inside them and builds the games on your PC. No game files come with the download.
- **The games run at arcade speed.** The arcade ran at 57.52 frames a second, not 60, and the Mini's screen is
  retimed to match. When the Mini can't finish a frame in time, it shows the previous picture once more instead of
  slowing the game down, so the timing of your moves never changes. The processor runs a little faster while
  Virtua Fighter 2 plays.
- **The controls match the cabinet.** In Virtua Fighter 2, both rows of buttons are Guard, Punch, Kick from left to
  right, like the arcade. In Daytona USA the stick steers and the buttons work the pedals and gears, eased like
  the Saturn version so a digital stick can take corners smoothly. You pick a course and transmission and enter
  your initials on the high-score table, as in the arcade.
- **You can pause and save.** Press **Coin + Start** together for a pause menu: Continue, Save Game, Load Game,
  Restart or Return to Menu. Saves go to the stick, and the Mini's own menu offers them as save slots.
  **Coin + Z** and **Coin + C** change the volume.

<p align="center">
  <img src="docs/acm/cabinet-framebuffer.png" alt="Virtua Fighter 2's attract mode, captured from the Astro City Mini's own screen" width="560">
  <br><sub>Virtua Fighter 2 running on the Mini, captured from its screen</sub>
</p>

<p align="center">
  <img src="docs/acm/vf2-cards.png" alt="Virtua Fighter 2 menu artwork: title, a fight and the player select" width="800">
  <br>
  <img src="docs/acm/daytona-cards.png" alt="Daytona USA menu artwork: title and two races" width="800">
  <br><sub>The menu artwork Setup adds for each game, captured from the Mini's renderer</sub>
</p>

<p align="center">
  <img src="docs/acm/setup-wizard.png" alt="Astro City Mini Setup: the file check, the connect page and the finished page" width="800">
  <br><sub>Astro City Mini Setup: it checks your files, tells you when to plug in, and finishes with a backup on your PC</sub>
</p>

## What you need

- An original Astro City Mini (not the Mini V or the Egret II Mini), its USB cable and a USB stick of 2 GB or more
- A Windows 10 or 11 PC
- The official [ACM-CFW kit](https://github.com/acm-cfw/acm-cfw.github.io/releases/tag/acm-alpha-v0.1)
  (`acm-install_20221203.zip`), left zipped beside Setup
- Your own MAME 0.289 `vf2` (Version 2.1) and `daytona` (Revision A) sets, plus `model1io.zip` if your Daytona set
  lacks it

> [!WARNING]
> This is an alpha. It changes the Mini's built-in software. Keep the backup Setup makes. You use it at your own
> risk.

How it works on the inside: [tools/acm](tools/acm/README.md) (the Mini build) and
[tools/acm/owner-setup](tools/acm/owner-setup/README.md) (Setup and the install steps).

## Built on Virtua Fighter 2 Recomp

Astro City Mini - Remodeled is a fork of [Virtua Fighter 2 Recomp](https://github.com/mr-finster/vf2-recomp) by
Mr Finster, which turns the arcade game into a native PC game for macOS, Windows and Linux / Steam Deck. The Mini
versions of both games are built on its recompiler and its Model 2 emulation. For the PC version and its features
(render scales up to 6x, widescreen, smooth motion, online play, random fighters and secret characters), see the
upstream project: [play it in a browser](https://vf2-recomp.pages.dev/),
[download it](https://github.com/mr-finster/vf2-recomp/releases/latest) or
[watch the trailer](https://youtu.be/cUXXvIGlZ2c).

## How it works

The recompiler (`src/rec`) finds the i960 program's code with an address map (`src/rec/vf2_map.cpp`: where the
functions start and where the indirect jumps lead, no bytes from the ROM), made from coverage runs, and turns it
into native code with SLJIT as the game starts. Around it, code from MAME runs the rest of the Model 2A board: the
TGP, the geometrizer and polygon renderer, the tile chip and the sound board's 68000 and SCSP. On the PC, the SDL 3
host composites the picture, scales and shapes it, and fills in the frames between the arcade's for smooth motion.

On the Mini, the same recompiled program and board code run on its ARM processor, with a small frontend of its
own in place of the SDL 3 host, and the 3D drawn on the Mini's Mali-400 GPU with OpenGL ES 2.0. Details:
[tools/acm](tools/acm/README.md).

## How it's made

Made with the help of AI coding tools. Every build is checked against the arcade: the recompiled i960 program runs
side by side with MAME's interpreter, and the pictures, RAM and sound are compared frame by frame with MAME's.

The whole story, with how the AI-assisted work was organised and checked: [docs/HOW-IT-WAS-MADE.md](docs/HOW-IT-WAS-MADE.md).

## Credits

Built on MAME's work on the Model 2: the i960 core and disassembler (Farfetch'd, R. Belmont), the 68000 core and
the TGP (Olivier Galibert), the Model 2 driver and video (R. Belmont, Olivier Galibert, ElSemi, Angelo Salese,
Matthew Daniels), the System 24 tile chip (Olivier Galibert), the SCSP and its DSP (ElSemi, R. Belmont), the
polygon scan converter (Ville Linde, Aaron Giles) and more (`third_party/mame/README.md` lists every file and its
authors), all BSD-3-Clause. Also RmlUi (MIT), stb_image (Sean Barrett, public domain / MIT), SDL 3 (zlib),
FreeType (FreeType License), zlib, the Barlow Condensed font and, for the menus' Korean, Japanese, Chinese and
Cyrillic, Noto Sans (all SIL Open Font License).

Thanks to everyone who tested and reported: [duartepedro03](https://github.com/duartepedro03) and
[MagitekArmor](https://github.com/MagitekArmor) (performance and the GPU renderer on Windows),
[alex2005jp](https://github.com/alex2005jp) (older graphics cards), [darethejackal](https://github.com/darethejackal)
(Steam Deck), [vmicka72](https://github.com/vmicka72), [svera](https://github.com/svera) and
[terryarcade](https://github.com/terryarcade).

The Astro City Mini Setup uses the [ACM-CFW](https://github.com/acm-cfw/acm-cfw.github.io) project's installer kit,
which you download from that project, plus libwdi (LGPL), BusyBox (GPL-2.0) and the Inter font (SIL Open Font
License).

Astro City Mini, Virtua Fighter 2 and Daytona USA are SEGA's. This project is not affiliated with or endorsed by SEGA.

## Licence

MIT for this project's own code: see [LICENSE](LICENSE). Code from MAME keeps its BSD-3-Clause licence and notices;
the rest of `third_party/` keeps its own, and the fonts (Barlow Condensed, Noto Sans, JetBrains Mono:
`assets/fonts/README.txt`) the SIL Open Font License. The art, the
player select's painted sides (`assets/backgrounds/select.png`) and the app icon (`assets/icon/`, drawn by
`tools/release/make_icon.py`), is by Mr Finster under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Support

Virtua Fighter 2 Recomp is Mr Finster's work. If you enjoy it, you can [buy them a coffee](https://buymeacoffee.com/mrfinster).
