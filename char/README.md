# vchar: characters as shapes on a skeleton

A model is bad at writing a character as vertices. vchar lets it write the character the way a
person would describe one instead: a skeleton with proportions, and named shapes (capsules,
ellipsoids, boxes, tori) attached to its joints and blended together. vchar turns that text into
a turnaround sheet the model can look at and critique, and into a game model: a mesh, a skeleton,
skin weights, a walk cycle and baked color, normal and roughness/metal maps, in one `.glb`.

```
vchar preview FILE.char OUT.png [name=value ...]   a turnaround sheet: four views and the face
vchar export FILE.char OUT.glb [name=value ...]    the game model (also OUT_game.png, OUT_walk.png)
vchar compare FILE.char PREFIX                     the dense model against the game model (PSNR, SSIM)
vchar fit FILE.char name=value ...                 finds those values of the file's params from pictures
vchar joints FILE.char                             the skeleton's points, for writing parts
```

Build it with `../vu build vchar.vu -o vchar`. `chars/` has five characters: a knight, a goblin, a
robot, a wizard and a fox-folk traveler.

## The format

One item a line, `KIND NAME key=value ...`; `#` starts a comment.

```
name Robot
material paint #e2a81c rough=0.45 metal=0.2
param bulk 1.0
skeleton humanoid height=1.75 shoulders=1.25 arms=1.05 legs=0.95 head=1.15
part chestbox box at=@chest+0,0,0.01 size=0.2*bulk,0.16,0.13*bulk round=0.035 color=paint
part upperarm capsule a=@upperarm_l b=@forearm_l r=0.055 r2=0.05 color=paint blend=0.004 mirror
cut seam box at=@chest+0,-0.09,0.14 size=0.21,0.003,0.02 color=stripe
```

- `skeleton humanoid` builds 19 bones in an A-pose (arms 45° down): hips, spine, chest, neck, head,
  and clavicle, upperarm, forearm, hand, thigh, shin and foot with `_l` and `_r`. Its keys scale
  parts of it: `height` (meters), `legs`, `arms`, `shoulders`, `hips`, `neck`, `head`, `torso`.
  The character faces +z and its left is +x. Besides the joints, the points `headtop`,
  `fingertips_l/r`, `toe_l/r` and `heel_l/r` can be named.
- `bone NAME parent=P at=POINT [tip=POINT]` adds a bone (a tail, a cape, ears); its tip can be
  named as `NAME_tip`.
- A point is `x,y,z`, `@joint` or `@joint+x,y,z`. Every number can be an expression over params
  (`0.2*bulk`).
- `param NAME VALUE` declares a number; `name=value` on the command line overrides it.
- `material NAME #rrggbb rough=R metal=M`; `color=` takes a material or a `#hex`.
- `part NAME SHAPE ...` adds a shape and `cut NAME SHAPE ...` carves one away (from the parts
  listed before it). Shapes: `sphere` (`at`, `r`), `ellipsoid` (`at`, `size`), `capsule` (`a`,
  `b`, `r`, `r2` for a cone), `box` (`at`, `size`, `round`), `cylinder` (`a`, `b`, `r`, `round`),
  `torus` (`at`, `r`, `r2`). `rot=x,y,z` turns it (degrees), `blend=` melts it into what's there
  over that many meters, `mirror` makes the other side's copy, and `bone=` ties it to a bone
  (otherwise the bone nearest it).
- Surface detail that the game model gets in its normal map: `bump=noise|wrinkle|scales|bands`
  with `amp=` (meters) and `freq=`.
- `grow BONE F` scales a bone's subtree (`grow head 1.25` for a bigger helmet) and `scale F`
  the whole character (`scale 0.7` and `grow head 1.2` make a child).

## How it works

The shapes make one signed distance function. `mesh.vu` meshes it with surface nets over sparse
8³ blocks; `raster.vu` draws the sheets in software and `png.vu` writes them. For export,
`rig.vu` weights each vertex by its distance to the parts of each bone (the four nearest bones)
and makes a 24-frame walk; `bake.vu` packs one texture tile per quad and bakes color, a
tangent-space normal map of the full-detail surface, and roughness/metal; `glb.vu` writes glTF
2.0. `fit.vu` renders soft thickness pictures (how much of each ray lies inside the character,
the surface smoothed over a few millimeters), which change smoothly with the params, and steps
the params toward target pictures with Levenberg-Marquardt, from blurry to sharp.
`check_sdf.vu` checks that the distance function's culling never changes its value.

## What was measured (Apple M1 Max)

- Speed: a preview takes 0.24 to 0.55 s, an export 1.2 to 1.6 s.
- Designing: each character took 2 to 4 rounds of writing, looking at the sheet and fixing.
- Game-ready: all five `.glb` files load in Godot 4.7 skinned, with all three maps, tangents and
  the walk; the walk shows no tearing.
- Editing: longer arms took 1 changed line, a bigger helmet 1 line, a child 2, a tail 7 (3
  bones and 4 parts), a sword in place of a staff 5 lines.
- Fidelity: against the dense surface (0.5 to 1.8 million triangles), the game model (15k to
  23k triangles with its maps) scores SSIM 0.76 to 0.92; the same mesh without maps 0.66 to
  0.89. Thin, sharp features (a helmet rim, a visor slit) come out jagged: the mesh is uniform.
- Fitting: the robot's five proportions (height, shoulders, arms, legs, bulk), started 8 to 40%
  away, were found from pictures alone within 0.6% with noise of 1 cm a pixel, and within 2.6%
  with 3 cm, in under 2 s. The target pictures had surface detail the fit's own pictures leave
  out. Without the blurry first stage, the same far starts stuck (one param 95% off).
