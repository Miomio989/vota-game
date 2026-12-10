# VotA - dev notes, v0.00.00.2 "The Drowned Grove"

## Planning (critical juxtapositions)
| Cheap / generic | What was done instead |
|---|---|
| vector-looking sprites, flat colour | sprites are **rendered from real 3D meshes** (swept/lofted, welded surfaces, sculpted head, painted face texture, bump-mapped materials, SSAO, rim light, outline pass), fixed 2:1 camera + uniform light like Diablo II |
| primitives glued together | one continuous loft per limb/torso, skinned (linear blend) to a 16-bone rig; no detached limbs |
| sliding feet, swaying | foot-planted IK gait (stance foot moves at exactly the ground speed: `walk 1.10 m/s`, `run 3.00 m/s`), pelvis support-height solver, ballistic flight phase when running |
| stiff hair / cloth | Verlet simulation: 21 hair locks, 13x6 chlamys cape, 14 pteruges (collide with body capsules + ground), spear pennon; wind = opposite of travel |
| tiled-texture ground | ground is **inverse-mapped from the iso view** with world-space painted textures, splat transitions, canopy shade, corruption glow; baked to 512px JPG chunks |
| fake water | baked 8-frame seamless loop: wave normals, Fresnel sky reflection, lily pads, and a faint crimson "wrong moon" glint |
| flat UI | bevel-lit bronze/gold height-field metalwork (orb frames, Greek-key bar plate, gems), animated liquid orbs with glass |
| sample-pack audio | everything synthesized in numpy: mud footsteps, formant voice, FM mosquito buzz, tree creaks, 96 s modal score (D Phrygian-dominant: pads, formant choir, flute, cimbalom, taiko, bell) with convolution reverb, seamless loops |

Setting: German/Hungarian wetland grove at night. "Wrongness" kept subtle: crimson embers that rise instead of fall, a red moon-glint on the water, rare violet-red willow fronds, glyph-carved menhirs, glowing knot-eyes in the trees, a slow crimson breathing of the vignette, ember glow in the ruined hearths.

## Layout
- `vota.py` - the game (PyGame). `assets/` - everything the game loads. `tools/` - how assets are produced. `visual-preview/` - dev renders of the 3D models (not game assets). `docs/screenshots/` - headless gameplay captures.
- `tools/mbse3d.py` + `raster.c` - C G-buffer rasterizer + numpy shading renderer. `archonite.py` / `archonite_anim.py` - hero model, rig, physics, animation, sprite render. `world_assets.py` - mosquito, Gnarlroot, willows, ruins, props. `paint_textures.py` - **APainty** brush scripts (oil / flat-oil / sponge / splatter / fur; strokes wrap the canvas edge so textures tile) -> `assets/textures`; the generated `.apt` scripts are in `tools/paint/`. `build_world.py` - map, collision, ground bake, water. `build_ui.py`, `build_audio.py`.
- Rebuild: `python tools/paint_textures.py <APainty dir> assets/textures` -> `python tools/world_assets.py assets/sprites` -> `python tools/archonite_anim.py assets/sprites/archonite` -> `python tools/build_world.py assets` -> `build_ui.py assets` -> `build_audio.py assets`.

## Gameplay in this build
Archonite only: move / run (click, WASD), walk (Shift), spear thrust (LMB on enemy or Space). HP orb, "Faith" orb (fills on hits; no skills yet), no inventory. Mosquitoes hunt and stab (10 m aggro, ~46 HP); Gnarlroot cannot move but slams anything within ~3 m (170 HP). 5-slot bar is present for future skills.

## Honest limitations / next steps
- Face and hands are readable at game scale only; a hero close-up (portrait / character sheet) needs a hand-painted pass with APainty over a high-res render.
- Sprites have no hand-painted raster pass yet (rim/outline/grading are computed). Painted-over detail on the hero, trees and ruins is the next quality step.
- Hero idle has no leg weight shift beyond a small sway; no run-to-stop transition. Mosquito legs are thin lines at this scale (a heavier chitin silhouette would read better).
- Audio is synthesized offline and has only been checked numerically/with a dummy device in the sandbox, not by ear.
- Enemies path by steering only (no A*); the grove has no scripted encounters, loot or XP yet.
