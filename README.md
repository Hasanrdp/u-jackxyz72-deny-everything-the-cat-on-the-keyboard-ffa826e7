# Deny Everything: The Cat on the Keyboard

[![make.fun bounty](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/Hasanrdp/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/Hasanrdp/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)

Caught mid-keyboard, paw still planted on the big red ENTER key, the other
paw raised in protest: "ME?!" Behind the accused, the mail window shows
exactly what the paws typed — `ASDF;LKJ QWERTY;; ZZZZ!!!!` — addressed
TO: BOSS, already SENT.

`main.py` paints the whole scene with the Python standard library only:
scanline spans into a 2048x2048 framebuffer, box-downsampled to a
1024x1024 PNG for clean edges, with a hand-authored 5x7 bitmap font for
the screen gibberish. The output is deterministic and pinned by byte
count and SHA-256 inside the program, so any drift in the drawing fails
loudly instead of shipping a different picture.

Run it with:

```sh
python3 -P -s main.py
```

It writes `entry.png` (to `/output/entry.png` when that directory exists).
