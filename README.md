# Secret of Evangelion (PlayStation 2): English Translation

This is an English fan translation of *Shinseiki Evangelion: Secret of Evangelion* (シークレット・オブ・エヴァンゲリオン,
CyberFront 2006, SLPM-66569) for the Sony PlayStation 2, by **shadwolf-labs**. The game is a mystery adventure
set during the TV series. You play Kyoya Kenzaki, an agent of NERV's Intelligence Division who answers
directly to Commander Ikari. Inside NERV and around Tokyo-3, you investigate sabotage, a murder and what
lies behind the loss of the Second Branch. Along the way you question Misato, Ritsuko, Kaji, the bridge crew
and the Children, and meet new faces such as Hitomi Kaga, a NERV scientist.

**Also known as:** Neon Genesis Evangelion: Secret of Evangelion. **Platform:** PlayStation 2 (PS2).

**Current version: 1.2** (22 December 2026). Download it from [Releases](../../releases/latest).

## Screenshots

![Title screen](screenshots/title.png)
![New Game menu](screenshots/menu.png)
![A time caption](screenshots/caption.png)
![Dialogue with Misato](screenshots/dialogue.png)
![Dialogue with Gendo](screenshots/dialogue3.png)
![Dialogue with Shinji, Toji and Kensuke](screenshots/dialogue2.png)
![The story map](screenshots/map.png)
![A place name](screenshots/location.png)
![Tutorial](screenshots/tutorial.png)
![A caption card in a movie](screenshots/movie_caption.png)
![A subtitled line in a movie](screenshots/movie_subtitle.png)
![Ending credits](screenshots/credits.png)

## Translated

- All story dialogue and game text, about 9,500 lines:
  - every route of the story
  - the side conversations and map talk
  - choices, menus, options, and save and load messages
- Pictures, about 370 of them:
  - the menus, the story map and its place names, and the location and information cards
  - the episode title cards, and the time and place captions
  - the tutorial pages
- Movies: the English is drawn by the game over the original movies while they play. This covers:
  - the caption cards and on-screen text (on black boxes)
  - the spoken lines that have no text on screen (as subtitles)
  - the ending credits: cast and staff, on a black band.
- Character name plates on the portraits follow the English names (Gendo, Toji).
- "Translation by shadwolf-labs" on the title screen.

Names and terms follow the ADV Films English release of the TV series (Shinji Ikari, Asuka Langley Soryu,
Misato Katsuragi, Ritsuko Akagi, Gendo Ikari, Kozo Fuyutsuki, Ryoji Kaji, NERV, SEELE, the MAGI, Entry Plug, LCL,
Unit-01 and so on). The full list is in [`docs/GLOSSARY.md`](docs/GLOSSARY.md).

## Patching

The patch applies to the Redump image of the game. The reprint (SLPM-55084) is the same image, so it works for
that too.

| Your copy (Redump) | Patch |
|---|---|
| `Secret of Evangelion (Japan).iso` | `Secret.of.Evangelion.English.v1.2.xdelta` |

Apply it to the `.iso` with [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) or another xdelta
patcher. The patcher refuses a file that is not the right image.

Checksums of the `.iso` before patching (Redump):

| Size | CRC32 | MD5 | SHA-1 |
|---|---|---|---|
| 1,835,171,840 | 2D652E24 | e380776b619aea17b8b343a22c679f83 | 00b4cb6d5942d0d0e8c0acc382bb4d0fee8325d2 |

The patched image is the same size as the original and fits a single-layer DVD. Its checksums are in the
release's `README.txt`.

The patched game is meant to run on a real PlayStation 2, burned to a disc or through the usual loaders. It was
tested in PCSX2.

## Known limitations

- The Japanese *Shinseiki Evangelion* logo on the title screen is left as it is, as in the original artwork.
  The English "Secret of Evangelion" is already part of it.
- The movies themselves are unchanged. Their Japanese captions are covered by black boxes with the English on
  top.
- Songs are not subtitled.
- Some voice lines in the movies were transcribed by speech recognition with several models, including one
  trained on anime, and checked by ear. A few short or noisy lines are best readings.

Reports are welcome in [Issues](../../issues).

## Building from source

The tools in [`tools/`](tools/) rebuild the translation from your own copy of the game. They need Python 3,
Pillow and numpy, on Windows (the picture lettering uses the Windows fonts Arial, Times New Roman and
Impact). This repository contains no game data.

1. Put the Redump `.iso` in the project folder under the name given in [`tools/game.py`](tools/game.py).
2. Copy out the few original files the build reads with `python -X utf8 -I tools/extract.py`.
3. Run `python -X utf8 tools/build.py`. It builds `test_j.iso`.
4. Run `python -X utf8 tools/release.py v1.2`. It makes the patch in `work/release/`.

[`NOTES.md`](NOTES.md) lists this game's formats and addresses. The English script is in
[`script/en/`](script/en/), the movie text in [`script/movies.json`](script/movies.json) and the picture text in
[`script/pics.json`](script/pics.json).

## Credits

- Translation and hacking: shadwolf-labs.
- *Shinseiki Evangelion* © GAINAX / khara / Project Eva; game © 2006 CyberFront.

This is an unofficial fan project, not affiliated with the rights holders. Please own the original game.

## Version history

- **1.2** (2026-12-22): the save, load and memory card messages and the save-slot titles are now in English.
- **1.1** (2026-12-22): fixed a freeze when START was pressed to skip the prologue (and other skippable
  scenes).
- **1.0** (2026-12-22): first release.
