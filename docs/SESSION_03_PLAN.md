# Session 03 plan - v0.00.00.3 "The Sunken Choir"

Studied: README guidelines (MBSE meta-framework), concept-key-art.zip (9 plates), past-projects.zip,
DEV_NOTES v0.00.00.2, full toolchain (`mbse3d.py`, `archonite*.py`, `world_assets.py`, `build_*`), `vota.py`,
all existing previews and gameplay captures.

## Critical findings (quality audit of v0.00.00.2)
| Flaw found | Verdict / fix |
|---|---|
| Hero wears ivory "shorts" (leg tubes painted fabric above z=.995) + 14 simulated pteruges straps | **Design error**: reads as a skirt. Key art 4/5 shows a one-piece **leotard** with high-cut leg line, gold trim, meander belt. Rebuild torso masking; delete pteruges sim entirely. |
| Boots are navy leather tubes with gold rings | Key art 5: **ivory white thigh-high heeled boots, gold straps/buckles**. Re-material + strap geometry. |
| Pauldrons are plain lathe caps (primitive look) | Key art 4: ornate **openwork filigree mantle**. Layered lames + scroll flourishes + pearls. |
| Cape is sapphire blue | Key art 4 shows **deep crimson** behind the gold mantle. Re-dye, gold border. |
| Hair = rigid yellow tubes, flat colour | More locks, wave sculpt, root->tip gradient, strand bump, fringe framing the face. |
| Face reads skull-like at close-up | Higher-res painted face texture (2048), softer socket displacement, refined lids/lashes/lips/brows, pearl earrings, meander diadem. |
| `visual-preview/` contains animation strips (sprite sheets), a game-sprite contact sheet and flat texture swatches | **Preview logic violation**: folder must hold only dev renders of the base models + in-game examples. Purge strips/sheets; regenerate turnarounds, close-ups, material-ball studies, multi-angle prop model renders; add framed in-game captures. |
| `archonite_anim.py` has dead duplicated method blocks | Rewrite cleanly; physics kept (hair/cape/pennon), pteruges removed. |
| Hero sprite ~102 px tall at 720p - weak presence | Render at 1.18x scale, larger frames; Diablo II hero presence. |
| No XP/levels/loot/skills/quests/minimap - not yet an "early MMORPG" | Add progression (XP, levels, stats), Faith skills (Nova / Charge / Aura), loot + inventory + potion belt, quest journal, shrines (save/heal), minimap with fog, area banners, death/respawn, boss encounter. |
| Only 2 enemy types, no scripted encounter | Add **Choir Wraith** (key art 9: robed bone-mask caster with golden sonic rings) and boss **Herald of the Abyss** (key art 1: porcelain multi-arm idol with gear core) at the ritual plaza (key art 8). |
| Willow foliage = sparse confetti; mushrooms = neon blobs | Denser drooping frond curtains, layered depth tones; mushrooms re-toned to fit palette. |
| Map is one grove pocket | Extend to 64 m: grove -> menhir avenue -> sunken ritual plaza (+ graveyard hollow), 4 named areas, shrine network, path baking. |

## Juxtapositions (generic vs professional)
- Generic: skirt-straps "close enough" -> Professional: exact key-art leotard silhouette, high-cut hip line, trim follows the cut.
- Generic: blue cape because "paladin" -> Professional: ivory/gold/crimson Baroque palette per key art, pearls + meander.
- Generic: preview folder as asset dump -> Professional: dev-only model renders (turnarounds, close-ups, material balls), game assets stay in `assets/`.
- Generic: more enemies by count -> Professional: one new caster archetype + one scripted boss with unique silhouette and attack language (golden rings / gnostic sigils).
- Generic: XP bar slapped on -> Professional: ornate Romanesque UI kit extension (icons painted, bevel metal, gnostic sigil frames) consistent with existing orbs.
- Generic: bigger map by scaling -> Professional: composed spaces (grove intimacy -> avenue vista -> plaza reveal), baked paths/lighting guiding the eye.

## Milestones (each pushed)
1. Plan + preview purge. 
2. Hero model remake (leotard, boots, mantle, hair, face, spear) + fresh turnarounds/close-ups.
3. Animation rewrite (idle weight shift, cleaner gait, attack lunge, cast/charge/kneel) + sprite rebuild at higher scale.
4. World expansion: textures (marble, plaza stone, filigree, ivory leather), shrine/menhir/statue/grave props, 64 m map, areas, paths.
5. Choir Wraith + Herald boss models/anims; mosquito silhouette fix; willow/mushroom quality pass.
6. Game systems: XP/levels/stats, Faith skills, loot/inventory/belt, quests/journal, shrines/save, minimap, banners, death/respawn, UI kit.
7. Audio: skill/loot/UI/shrine/wraith/boss SFX + plaza music layer.
8. Final polish: regenerate all previews (remove obsolete), gameplay captures, README changelog, DEV_NOTES update.

Budget notes: renderer ~0.15 s/frame (ss=2) -> full hero set ~4 min; world bake ~2 min; keep iterating.
