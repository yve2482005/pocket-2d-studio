# Animation system (v0.3.0)

## Rig
Hierarchical FK rig: pelvis -> torso -> neck -> head; shoulders -> upper
arm -> forearm -> hand; hips -> thigh -> shin -> foot. Local space:
origin at pelvis, +y down, limb angle 0 = down, positive toward +x.
Lengths/proportions, line width, head size, colors, expression and
shadow are configurable in the rig dict (JSON). v0.1 rigs load unchanged
(missing keys default). Two-bone IK (`animation/inverse_kinematics.py`)
and the gait foot-target IK keep feet planted and knees bending the
right way.

## Procedural presets
`animation/procedural.py: pose_at(name, t_seconds, params, rig_lengths)`
returns joint angles + root offset + squash from **absolute time** —
deterministic, frame-rate independent, identical in preview and export.

- walk: stance/swing phases, planted stance foot (root speed matched to
  stride x cadence), knee bend, counter arm swing, pelvis roll, torso
  counter-rotation, head stabilization, step bob. Params: cadence,
  stride, intensity, clearance, lean.
- run: distinct gait — longer stride, 34% stance with flight phase,
  high knee lift/clearance, pumped bent arms, forward lean, bigger bob.
- jump: piecewise anticipation crouch (planted feet, squash) ->
  takeoff extension (stretch) -> projectile parabola with apex tuck ->
  landing absorb -> settle. Params: height, duration.
- wave: shoulder raise + elbow bend, forearm/wrist oscillation with
  follow-through lag, head/torso response. Params: waves, duration.
- idle: breathing, subtle head/shoulder sway, 4s loop, bounded.
- point/punch/fall/sit remain keyframe-baked presets.

## Blending with manual keyframes
Applying a procedural preset stores `obj.procedural = {name, start_frame,
duration_frames, fps, params, manual_weight}`. Evaluation:
1. Procedural pose is the base (joints, root dx/dy, squash).
2. Joints with manual `joint:*` keyframes blend toward the manual value
   by `manual_weight` (default 1.0 = manual wins for that joint).
3. Manual x/y keyframes set the root base position; procedural travel/
   bob is added on top. Rotation/scale/opacity keyframes apply as before.
Use the Joint panel in the editor to rotate joints and key poses;
"Clear Proc." removes procedural motion. `apply_preset(..., bake=True)`
instead writes sampled keyframes for full manual editing.

## Interpolation
Step, linear, ease-in, ease-out, ease-in-out, cubic Bezier, Hermite.
Joint/rotation tracks interpolate along the shortest angular path.

## Rendering
Supersampled anti-aliasing (2x for preview/small outputs <=960px
tall, Lanczos downscale; 1x at full export res for Android speed), rounded caps/joints, hand/foot shapes, optional ground
shadow and facial expressions (neutral/happy/surprised), consistent
stroke widths. Export still streams frame-by-frame.

## Limitations
- Procedural root travel is added to manual x; to walk in place, set
  stride small or counter-keyframe x.
- Squash applies to character scale only, within 0.9-1.07.
- Android device verification still pending (see FEATURE_REPORT).
