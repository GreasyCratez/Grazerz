
## Reskin 2026-12-14: face print redone to look like the real pedal (0.2.0)

The user: the 3D pedal was right, but the print on it "doesn't really resemble the original enough to know what it
is." Audit against `briefs/Grazerz-ref/photo_front.jpg`:

| Part | Real pedal | Ours before | Ours now |
|---|---|---|---|
| Artwork | full-bleed two-ink screen print: big slate-navy animal silhouettes, chunky white skeletons with navy contours, thin navy echo lines on the orange | a few thin black doodles, one soft grey blob, a grid | full-bleed navy silhouettes (~40 % of the face), chunky white bones outlined in navy, broken navy echo lines on the orange, white contour lines inside the navy |
| Subject | skeletal birds and creatures, wings | a crate-ribbed goat in thin line | ours: a herd of skeletal goats (grazers). The big one leans in from the top right, horns ribbed like record grooves, biting a 45; a small one tumbles down the left; flies with white veined wings; loose bones |
| Labels | white rounded lowercase, navy edge | Sedgwick Ave script, white with brown halo | Montserrat SemiBold with blur-rounded corners, white with a navy outline |
| Wordmark | huge white lowercase, navy shadow, maker name small above | home-drawn letters with a broken "g" | rounded Montserrat Bold "grazerz", navy edge and drop shadow, the Greasy lettering where the maker's name sits |
| Knobs | big white smooth caps, black line | R 24, knurled | R 27, flutes softened (depth 0.035) |
| Toggles | large chrome bats on big hex nuts | small | nut 0.15 in, bat 0.32 in, patches 66 x 86 |
| Navy in the render | deep teal-navy | (n/a) | enamel roughness 0.26, overhead reflector 480 W, key 1550 W, so the clear coat no longer greys the navy |

`face_paint.py` now needs scipy (distance transforms for the echo lines). `build_all.py` does not run it.
Q-Links.json byte-identical to 0.1.1; the deck is unchanged.

## Desk and margins (0.2.1)

Both pedal pages lie on `tools/chassis/desk.png` (`render_pedal.py -- --desk`, wood from `desk_wood.py`), 26 px round
the deck, pedal at 95 %. Draw order: desk, pedal plate, deck. Toggle patches are cut 8 px at the top (`TOG_CUT`) so
their keys clear the knob cells. BENT unchanged.
