# Story movies: burned-in captions translated (2026-12-22)

All English is in script/movies.json ("caps" = replaced Japanese caption, "boxes" = black box + English
over footage). ASCII only. Names per docs/GLOSSARY.md.

## Times in "boxes" (important)
moviecap.py turns box times into picture numbers with x23.976. Some movies run at 29.97 (STM051, STS00,
STS01, EVA_ED, E17_00, E17_01, E18_00, BM0302) or 24.000 (EVA_OP) pictures a second. Their box times are
already scaled to match that (real seconds x 1.25 for the 29.97 movies), so they land on the right pictures.
Side note for whoever re-encodes: the bit-rate formula (moviecap.py line ~474) also assumes 23.976.

## Per movie (captions translated / caption slots; boxes)
| Movie | Caps | Boxes | Notes |
|---|---|---|---|
| 00 | 14/15 | 2 | "Stop it!" and "Father, stop it!" cards missed by scan, added as boxes; #11 left null |
| STM051 | 16/17 | 2 | same two cards as boxes |
| STS00 | 22/23 | 0 | narration |
| 01, STM071 | 12/12 | 0 | |
| 01A, STS061 | 14/14 | 0 | |
| 01B, STH031 | 11/11 | 0 | |
| STS01 | 15/15 | 0 | narration |
| 03, STM091 | 4/4 | 0 | |
| 05 | 12/12 | 0 | |
| STM101 | 13/13 | 0 | |
| 06 / 06A | 10/10, 13/13 | 1 | box "Unit-01 Freeze Lifted" (missed by scan) |
| STM111 / STS111 | 9/9, 12/12 | 2 | + box "Unit-02 Cannot Activate" (missed by scan) |
| 07, STS121 / 07A | 19/21, 17/19 | 0 | 2 slots null (not captions) |
| STH072 | 15/16 | 0 | |
| 08, STH091 | 6/6 | 0 | |
| 09, STH092 | 14/14 | 0 | |
| 10 | 7/7 | 0 | |
| 11, STS141 | 8/8 | 1 | box "Level-One Battle Stations" (missed by scan) |
| STM141 | 1/1 | 0 | |
| INS000 / INS007 | 0 | 0 | logo / not captions |
| INS003 | - | 4 | old single box replaced by 4 place cards; subs kept unchanged |
| INS008 | 1/1 | 1 | "Type-D Danann Barrier"; box "JSSDF Direct Occupation Approved" |
| EVA_OP | 13/13 | 5 | boxes for Sortie, The Vanished Unit-04, Conspiracy, Intrusion, Dummy System |
| EVA_ED | - | 20 | staff credits as 20 English pages on a black band (y 52 to 330-412) |
| E17_00 | - | 3 | Meanwhile / First Municipal Junior High / Toji Suzuhara |
| E17_01 | - | 2 | Meanwhile / NERV First Branch, USA |
| E18_00 | - | 8 | Meanwhile / Japanese Airspace / 6 radio lines (spoken lines already shown as Japanese text) |

## Checked
Every box previewed (E17/E18 with a separate script, see below). All caption layouts checked by a
geometry script (rows inside the picture); a sample of about 40 caption previews looked at.

## Uncertain / for the user
- E17_00, E17_01, E18_00 are 640x384, not 640x448: moviecap.py cannot process them yet (it reads
  640x448 pictures). Their box coordinates are in 640x384 pixels; the tool needs a fix before they build.
- EVA_ED: the black band hides most of the ending art for 3.5 minutes. Many romanized staff names are
  guesses from kanji (especially CG colorists, clean-up staff, "Ripo Gondawara", "Mugihito").
- Red OP cards (4 of the 5 boxes) are now white text.
- OP newspaper-headline montage (~83-86 s) and signs inside footage left untranslated on purpose.
- Guesses: "Type-D Danann Barrier", "First Municipal Junior High" (第壱中学校), "Freeze Lifted" (凍結解除),
  call signs "Ekta 64" / "Neopan 400" (as heard/written in the original).
- Several captions shortened to be readable in under a second (e.g. "So someone IS in there...",
  "Betrayal of Trust", "The only way to hit the stratosphere.").
- Removed by mistake: the older preview images work/movies/prev/00_00..00_14.png (regenerate with
  `moviecap.py preview 00 work/movies/prev` if wanted).
