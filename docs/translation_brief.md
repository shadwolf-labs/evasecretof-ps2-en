# Translation brief - for helpers and for reference

Game: *Secret of Evangelion* (PS2, CyberFront 2006). A mystery adventure set during the TV series (between the
Fourth Child and the end of the series): the player is **Kyoya Kenzaki**, a cool, professional agent of NERV's
Intelligence Division who answers directly to Commander Ikari. He investigates sabotage, a murder, the Unit-04
/ Second Branch disaster, the Dummy System, SEELE and the Human Instrumentality Project, moving around NERV
and Tokyo-3, questioning people (Misato, Ritsuko, Maya, Hyuga, Aoba, Kaji, the Children ...) and meeting new
characters: Hitomi Kaga (a NERV scientist), Hajime Suruga, Yuji Katori, Mitsuru Wakatake, and the foreign
agents Hawk and Porter. Tone: serious spy/detective drama, some tense action, some quiet personal scenes.
Several routes (main story SCM, Hitomi's route SCH, Kenzaki's route SCS), side talks (SB*, CC*), map talk (DM*).
Work folder: the project folder.

**Only write your own `script\en\NNN.json` file(s)** (NNN = your batch numbers). No emulators, no disc builds,
don't edit tools, the glossary or any other file. Don't touch other project folders.

## Input
`script\batches\NNN.tsv` (UTF-8, tab-separated): id, label, face, voice, japanese.
- Lines are in story order, grouped by script label (one label = one scene). Read neighbouring lines for context.
- `face` = whose face picture is shown with the line (= who speaks, or Kenzaki's own narration/thoughts):
  FC00 Shinji, FC01 Rei, FC02 Asuka, FC03 Misato, FC04 Ritsuko, FC05 Kaji, FC06 Hyuga, FC07 Aoba, FC08 Maya,
  FC09 Gendo, FC10 Fuyutsuki, FC11 Kaworu, FC12 Hitomi, FC13 Suruga, FC14 Katori, FC15 Wakatake, FC16 Hawk,
  FC17 Porter, FC18 Toji, FC19 Kensuke, FC20 Hikari, FC21 Kenzaki (the player); TFCnn = the same person on a
  phone/monitor. Empty face = no picture (work out the speaker from context; scenes without faces are often
  cutscenes, e.g. the prologue: Gendo, Fuyutsuki, Kaji). `voice` = a voice clip number (voiced line); Kenzaki
  is never voiced.
- **The game shows no speaker names** (the face picture shows who talks): write only the spoken words, no
  name labels, no quotation marks around a whole speech. Narration is plain sentences.
- Japanese quoted speech inside narration (「…」) becomes "..." in English.
- `C` ids are short strings (choices, menu entries, debug menu items): keep them short (max 30 letters).

## Output
`script\en\NNN.json`, UTF-8 JSON object: `"_notes": "one line: what this batch covers"`, then `"ID": "English"`
for **every** id of the batch. Escape `"` as `\"`. If the file exists, keep its entries.
- No line breaks: the build wraps the text and splits long messages over two boxes itself (Japanese `\n` = ignore).
- A box holds about 140 letters (3 rows of ~46). Stay within one box where you can; two boxes are acceptable for
  long speeches. Never pad.

## Keywords `{...}`
Some lines contain keywords in braces: `{MAGI}`, `{A.T.}`, `{L.C.L.}`, `{ID}`, `{NATO}` ... They are drawn by a
separate instruction. Keep **the same number of braces, in the same order**; a line that starts (ends) with a
keyword in Japanese must start (end) with one in English. You may change what is inside: write `{MAGI}`, `{AT}`
(then " Field" after it in plain text: `{AT} Field`), `{LCL}`, `{ID}`, `{NATO}`, `{7.62x51}`. Example:
`プラグを回収するわ。\nなかの{L.C.L.}に注意して！` -> `I'll recover the plug. Watch out for the {LCL} inside!`.
A line with a keyword must fit one box (~140 letters).

## Fit (check with `python -X utf8 -I tools\fit.py script\en\NNN.json`; run it and fix every ERROR)
- Plain ASCII only: A-Z a-z 0-9 space . , ' " ! ? - : ; ( ) & / % +. No curly quotes, no em dash (write " - " or
  "--"), no "…" (write "..."), no accents, no full-width characters. 「」『』 = " ", ～ drop, ♪ drop, ― / ―― at
  the end of an unfinished sentence = "--".

## Style
- Natural, idiomatic English like the ADV Films English release of the TV series (dub and subtitles). Names and
  terms: docs\GLOSSARY.md (ADV wording: "Angel", "AT Field", "Unit-01", "the Commander", "Major Katsuragi",
  "Dr. Akagi", "Command Center", "the Committee"). A name or term not in the glossary: use the ADV form if
  there is one, else romanise simply; list it in your report.
- Voices:
  - Kenzaki (FC21, the player): calm, terse, professional, dry; polite to superiors ("sir", "Major"); his
    narration is cool and observant (past or present tense as the Japanese; keep it consistent within a scene).
  - Gendo: cold, very few words. Fuyutsuki: calm, old-fashioned, slightly ironic. Kaji: easy-going, sly, flirty.
  - Misato: cheerful/teasing off duty, sharp in a crisis. Ritsuko: cool, scientific, guarded. Maya: earnest,
    calls Ritsuko "Sempai". Hyuga, Aoba: casual bridge officers; crisp in operations.
  - Shinji: hesitant, polite. Rei: quiet, flat, few words, ellipses. Asuka: proud, loud, bossy, rude "you"
    (あんた), insults ("idiot", "Stupid Shinji"), calls Rei "Wondergirl" (ファースト/優等生). Kaworu: gentle,
    poetic. Toji: brash Kansai ("Yo", "man"). Kensuke: military otaku. Hikari: proper class rep.
  - Hitomi Kaga: a scientist; work out her manner from context (formal at first, warmer on her route).
  - Hawk, Porter: foreign agents: hard, curt.
  - Military/operations lines: crisp radio style ("Target confirmed!", "Pattern blue!").
- ！！ = "!!", ！？ = "!?", …… / … = "...", ―― = "--", ー stretched words = "Ahhh", "Nooo". Keep stammers.
- Honorifics -さん -くん -ちゃん -様: drop (剣崎くん = "Kenzaki"); 加賀さん = "Ms. Kaga" when polite, else "Kaga".
- No translator notes. Song lyrics (if any): write `null` and say so in your report.
- Debug menu strings (【デバッグ】, （デバッグ）, DEBUG用): translate plainly ("[Debug] Branch by parameter").
