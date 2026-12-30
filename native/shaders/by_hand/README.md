# Programs by hand

Compute and mesh programs that run in the place of the pack's own on Radeon RX 9000 cards. The finished ones stand in `crates/hustler-pc/shaders/by_hand`
and are part of the program (`render/by_hand.rs`); the pack is not changed, so nobody's has to be made again. Each runs only where the pack binds what it
was written for. `LARP_NATIVE_BY_HAND=0` turns them off, `=1` tries them on another card. A program that asks for waves of a width
the card does not have is left out, and if the driver refuses one, the pack's own runs. They are compiled ahead of play like all others.

Nearly all of the work written by hand is that of **recompdev/Tequila** (`shaders/native`, commit 2f7e0130, GPL-3.0). Changed here:

* the registers, so that they are the ones of the pack this translator makes;
* mesh programs: the word of the byte shifts is one place earlier (our root signature has no zero word before it);
* mesh programs in `mesh`: 128 vertices and 128 triangles are announced at once, and what is not used shows nothing. Counting first was slower on
  RDNA 4. `mesh_counted` holds what is faster as its authors have it.
* whole-number textures are read as such, and what our pack does not bind is reached through the title's own table of views;
* what the title rounds to half is rounded to the nearest, not cut (`71883e40620a567a`, 52 places), and sums are added in the title's order where that
  brought the results closer (`34fb51b8a0312e82`, `940c2635dc1312f4`, `f0c91b4d2578f5bf`).

## To make them again

All 24, from the folder `native`, with the Windows SDK 10.0.26100 (dxc 1.9.2602; `dxcompiler.dll` and `dxil.dll` lie beside `dxc.exe`):

```text
packtool unpack <render.pack> <pack>
python -I shaders/by_hand/build.py <folder of dxc.exe> <folder to write to> --pack <pack> [hash ...]
```

`render.pack` is the one the launcher prepared, in `cache/native/<number>`. Each program that comes out is compared with the finished one; with these tools all
24 are the same bytes. Three kinds of them:

* 16 are compiled from the sources in this folder.
* `2dc364df5d3278b8` is `shaders/replace/2dc364df5d3278b8.compute.hlsl` of this repository. `build.py` has the registers of the pack for it.
* Seven are the pack's own programs, changed by rule (below): `17e736204a05a105`, `24da8a76ee9d2bda`, `2da4beb386509b77`, `34992f2b65a789a5`, `5964b734c70b91eb`,
  `6529806404cec985`, `982f3cccd5c04294`. Only they need the pack; without `--pack` they are left out. For each: `dxc -dumpbin`, the rule, IDxcAssembler, IDxcValidator.
  `2da4beb386509b77` and `982f3cccd5c04294` have a source here as well, which is slower and is not used.

`LARP_PC_RENDER_SWAP=<folder>` tries a changed one without a build. When the translator binds a program otherwise, its registers have to be compared again and its
mark in `by_hand.rs` renewed (`they_all_fit_the_pack` says which).

Times are of one RX 9060 XT without the title, on kept passes and draws of real frames: a dispatch, or one of 256 draws. "Apart" is how
far the results are from the pack's program over all kept passes; buffers that differ by themselves when the pack's program runs twice are left out
of it. Other cards were not tried. These passes are 1712x960 (FSR Quality at 1440p); 2560x1440 is below the table.

| program | what it does | pack | here | apart |
| --- | --- | --- | --- | --- |
| `39f0e9aeb156a61c` | screen probes, the choice of rays | 0.632 ms | 0.035 ms | 12 passes, 578 words |
| `34fb51b8a0312e82` | diffuse and specular light over time | 0.282 ms | 0.215 ms | 12 passes, 75873 words, nearly all by the last step; 170 by more than 4 % |
| `71883e40620a567a` | reflections over time | 0.221 ms | 0.072 ms | 12 passes, 350 words, none by more than 4 % |
| `940c2635dc1312f4` | the final gather, translucent tiles | 0.263 ms | 0.166 ms | 12 passes, 1861 words, 20 by more than 4 % |
| `8cb27ccf2d50c606` | radiance of the probes, a tile at a time | 0.218 ms | 0.108 ms | 12 passes, 10 words |
| `f0c91b4d2578f5bf` | material masks: normal, roughness, layer | 0.147 ms | 0.103 ms | 3 passes; the normal at 3 % of the points, at 0.1 % by more than 4 % |
| `488b12f581b37bfc` | the material mask of the last frame | 0.103 ms | 0.089 ms | 3 passes, 72 words |
| `982f3cccd5c04294` | 8x8 tiles put together, 644x360 | 0.102 ms | 0.093 ms | 3 passes, 43352 words, 20521 by more than 4 %; the pack's own program without the checks below is exact at 0.097 ms and to be preferred |
| `84cab312955c0693` | two grids of samples weighted by brightness | 0.070 ms | 0.050 ms | 3 passes, none |
| `2f03a2df10503cef` | depth hierarchy, tile kinds | 0.052 ms | 0.051 ms | 3 passes, none |
| `2da4beb386509b77` | six smaller pictures weighted by colour | 0.038 ms | 0.035 ms | 3 passes, none |
| `bad01f53f53248e5` | sorts 16x16 tiles by depth | 0.038 ms | 0.035 ms | 3 passes, none |
| `93cbd0fbe56c13e3` | the smaller picture weighted by brightness | 0.036 ms | 0.032 ms | 3 passes, none |
| `8f9eb68d0c6dd5cf` | skinning | 0.008 ms | 0.008 ms (-5 %) | 3 passes, none |
| `b7a81f5b96f4ca93` | mesh, 9 groups | 0.292 us | 0.271 us | positions none, the rest at most 0.06 % |
| `ea2eadde55090b27` | mesh, 14 and 25 groups | 0.567, 0.961 us | 0.448, 0.750 us | positions none, the rest at most 0.008 % |
| `4ee6e34d8e008c63` | mesh, 3 groups | 0.570 us | 0.487 us | positions none, the rest at most 0.00003 % |
| `792314eae4f7da77` | mesh, 1 group | 0.201 us | 0.147 us | positions none, the rest at most 0.005 % |

At 2560x1440 (FSR at native resolution), one pass each of eight of them, downtown:

| program | pack | here | apart |
| --- | --- | --- | --- |
| `2dc364df5d3278b8` | 1.399 ms | 1.013 ms | 1075 words, 14 by more than 4 % |
| `71883e40620a567a` | 1.188 ms | 0.387 ms | 265 words, none by more than 4 % |
| `34fb51b8a0312e82` | 0.755 ms | 0.574 ms | 8201 words, 48 by more than 4 % |
| `f0c91b4d2578f5bf` | 0.366 ms | 0.251 ms | the normal at 4 % of the points, at 0.2 % by more than 4 % |
| `982f3cccd5c04294` | 0.346 ms | 0.327 ms | none |
| `488b12f581b37bfc` | 0.221 ms | 0.206 ms | 21 words, 2 by more than 4 % |
| `6529806404cec985` | 0.116 ms | 0.115 ms | 88 words, none by more than 4 % |
| `bad01f53f53248e5` | 0.082 ms | 0.083 ms | none |

Compare at more than 2048 pixels too: from there on a half cannot hold every whole number. `71883e40620a567a` once cut the pixel's place there and
was wrong right of that column, which no narrower pass showed.

Tried and left out, slower than the pack's on this card: `57724872` +9 %, `11bbed94` +21 %, `ab5455fc` +100 %, `0a5ecfee` +21 %, `0c02` +43 %,
`1171` +30 %, `5b6eed17` +20 %, `5c6224a6` +55 %, `bfad` +108 %; mesh `29f7805f` +21 %, `df4b2c77` +32 % (+415 % as it was), `a6a6702e` +16 %, `5cde73a5`.
Left out because the results differ and the reason is not known: `a53a7977` (-35 %, single points of the probes), `cb6adcc6`, `5cf00dc3`.

## The pack's own programs, two things changed

No source here: the pack's machine text was changed by rule (`by_rule.py`, tests in `test_by_rule.py`), put together again and measured in the same way.

* The long rounding to half (some 20 whole-number operations) became the card's own conversion with the rounding to the nearest even before it. Only seven
  compute programs of the pack hold it, 360 places in all. It is the same for every number but those below the smallest normal half, which can be one step off, and those between the largest half and infinity.
* The checks that "nought times anything is nought" are gone, where the number that is checked is one of the two that are multiplied (`z == 0 ? 0 : x * y`
  stays). They were kept on purpose: nought times infinity gives no number, and a denoiser hands that
  on from frame to frame. So whatever is no number is written as nought, at the rounding or at the store. No kept pass had one, so this is not proven on real frames.

| program | pack | here | apart |
| --- | --- | --- | --- |
| `17e736204a05a105` | 0.082 ms | 0.049 ms | 12 passes, 62 words, 9 by more than 4 % |
| `34992f2b65a789a5` | 0.037 ms | 0.029 ms | 2 passes, 4 words |
| `6529806404cec985` | 0.037 ms | 0.031 ms | 2 passes, 54 words |
| `5964b734c70b91eb`, the rounding alone | 0.096 ms | 0.077 ms | 1 pass, none |
| `24da8a76ee9d2bda`, the rounding alone | 0.011 ms | 0.010 ms | 1 pass, 3 words |
| `2da4beb386509b77` | 0.038 ms | 0.032 ms | 3 passes, none (faster than the one by hand) |
| `982f3cccd5c04294` | 0.102 ms | 0.097 ms | 3 passes, none |

In the title, 1.1.4 beta 2 with VIrage, the same build with the switch off and on, 1440p, FSR Quality, no frame generation, two runs each in the order
on, off, off, on after a warm-up: downtown 21.41 -> 19.72 ms (+8.5 % frames), the Port Gellhorn road 19.17 -> 17.95 ms (+6.8 %). Beta 2 as released took
21.36 and 19.14 ms. More than half of it comes from `39f0e9aeb156a61c`. The mesh programs were not timed by themselves in the title.
