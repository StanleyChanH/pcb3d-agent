# Connectors: choosing `edge`, sizing `size` and `depth`

`connectors[]` drives the wall cutouts `build.py` creates. Wrong edge = cutout in the wrong
wall; undersized cutout = plug does not fit. Get both from the datasheet, not the footprint.

## Board coordinate frame

Origin = PCB origin, X right, Y up (mm). Edge names:

```
        top (max Y)
   ┌──────────────────┐
   │                  │
left│      PCB        │ right
(min X)               (max X)
   │                  │
   └──────────────────┘
        bottom (min Y)
```

## Deciding `edge` from component center + outline

1. Take the connector's `center` from board.json and the outline polygon (use the real
   polygon for non-rectangular boards, not the bbox).
2. Measure the perpendicular distance from the center to each edge; the **nearest edge is
   the edge the port faces**. Rectangular shortcut: compare center to the outline's midline.
   Example: 30x20 board, USB-C at center y = 1.4 → distance to bottom (y=0) is 1.4,
   to top (y=20) is 18.6 → `edge: "bottom"`.
3. Confirm direction with the part, because step 2 fails for parts placed far from their
   mating wall: check the LCSC 3D model / datasheet drawing for where the mating face is
   relative to the pins, and the footprint silk. The mating face must point **away from the
   board center**, out through that wall.
4. Sanity rule: connector `center` should be within one connector-body length of the named
   edge. If it is not, placement is wrong or the edge is wrong — fix at the source.

Set the corrected `edge` in `board-overlay.json` (see overlay.md).

## Sizing the cutout (`size`, `depth`)

- `size: [w, h]` — the opening in the wall, mm. Take the connector's **mating-face envelope**
  from the datasheet (the metal shell / plug opening, NOT the solder-side body), then add
  0.2–0.4 mm per side (loose fit; fdm-defaults.yaml `clearance.loose: 0.4` for generous
  pockets, `sliding: 0.25` for snug ones). `w` runs along the edge, `h` is the opening height.
- `depth` — pocket depth from the outer wall face inward, mm. Two constraints:
  1. at least `wall + clearance` (punch through the wall completely), **plus**
  2. enough room for the plug's overmold: measure the widest part of the plug the user will
     insert and give it 5+ mm beyond the shell depth, unless you accept a shallow face
     cutout with the plug standing off.
- Edge-mounted SMD parts often overhang the outline (bbox min < 0): their `center` can sit
  exactly on the edge (e.g. y = 0.0 for bottom). That is correct — the wall then wraps the
  overhanging shell.

### Starting points (verify against YOUR part's datasheet)

| type | suggested `size` [w,h] | suggested `depth` | notes |
|---|---|---|---|
| usb-c (receptacle) | [9.0, 3.3] | 7.0–7.5 | shell 8.94 x 3.26; slot 9.0–9.4 x 3.3–3.5 |
| usb-a (receptacle) | [13.0, 5.8] | 10–12 | shell 12.0 x 5.5 h |
| micro-usb | [8.0, 3.0] | 6–8 | |
| rj45 | [16.5, 13.5] | 18–22 | tall tab clearance |
| hdmi (type A) | [16.0, 7.5] | 12–15 | |
| barrel 5.5x2.1 | [6.5, 5.8] | 10–12 | OD 5.5 → hole d 6.0–6.5 |
| jst-ph-2 | [6.0, 4.5] | 6–8 | allow plug grip |
| button (tact 6x6, actuated through lid) | lid hole d 3.2 | through | actuator center from board.json |
| sd card (push) | [16.0, 2.5] | 14–18 | card must fully eject |
| headphone 3.5 | [d 4.0] circle or [4.0, 4.0] | 8–10 | |

All numbers are starting points — the rule is: datasheet envelope + per-side clearance,
depth = through-wall + plug overmold. Put the verified numbers in the overlay and cite the
datasheet row in your review notes.

## Worked example (board.example.json)

- `J1` USB-C at center [15.0, 1.4] on a 30x20 board → bottom edge (1.4 mm away) →
  `"edge": "bottom"`, `"center": [15.0, 0.0]` (port axis meets the edge), shell 8.94 wide →
  `"size": [9.0, 3.3]`, receptacle body ~7.35 deep → `"depth": 7.2`.
- `SW1` (tactile button, top face) → not a connector; the lid gets a d 3.2 actuator hole via
  `manual_cutouts` in design.yaml (see enclosure-design skill), or an embossed push-boss.
