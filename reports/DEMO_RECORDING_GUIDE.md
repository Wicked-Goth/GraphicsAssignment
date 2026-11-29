# Live demonstration recording guide (2–4 minutes)

The handbook asks for a real 2–4 minute screen recording. This guide is a
recording checklist, not a substitute for the student's own live capture.
Record the running game window (for example with the operating system's screen
recorder), then save the unedited recording as `reports/demo_recording.mp4`.

1. **0:00–0:25 — overview.** Start `py worms_garden_3d.py --seed 23`, show the
   full generated maze, HUD, apples, birds, water, start, exit, and minimap.
2. **0:25–0:50 — camera/projections.** Press `P` to switch projections, compare
   the shape of the maze, press `P` again, orbit with `Q`/`E`, and zoom with the
   mouse wheel.
3. **0:50–1:25 — movement and jumping.** Move down a corridor with WASD, turn,
   demonstrate the jump with `Space`, then show how a wall stops movement.
4. **1:25–1:55 — required gameplay.** Show an apple disappearing and score
   changing, a bird moving/flapping, and a particle burst after a pickup or
   hazard. If convenient, step into water once and explain the reset/jump rule.
5. **1:55–2:25 — graphics extension.** Press `G` to turn fog off and on. Point
   out how depth blends distant geometry toward the sky color.
6. **2:25–2:45 — second extension and debug.** Press `M` to hide/show the
   minimap. Show the renderer mode and the frame-time value in the HUD.
7. **2:45–3:00 — close.** If the last apple and exit are nearby, complete the
   level; otherwise state that the exit unlocks after all four apples.

Explain the effects in your own words. Do not claim a level transition unless
you actually trigger it in the recording.
