# Worm's Garden Adventure 3D

A small, playable 3D conversion of the supplied 2D maze game. The game keeps the
backtracking maze, four apples, nine water hazards, pursuing birds, scoring,
jumping, and level progression. The controllable character is now a small
animated person rather than a segmented worm; a fresh maze is generated at
every level. Geometry, camera transforms, clipping,
projection, lighting, triangle rasterization, and depth testing are implemented
in Python/NumPy; Pygame is only used for the window, input, timing, and HUD.
Pillow creates the grass and stone textures at startup.

## Run it

Tested with Python 3.13.15, Pygame 2.6.1, NumPy 2.5.3, and Pillow 12.3.0.
Python 3.10 or later is recommended.

### Easiest way on Windows

1. Download the repository as a ZIP from GitHub and extract it, or open the
   `GraphicsAssignment` folder you already downloaded.
2. Open that folder. It is the folder containing `Run Game.bat` and
   `worms_garden_3d.py` (not the parent course folder).
3. Double-click **Run Game.bat**. On the first run, it checks for Python and
   the game libraries. If those libraries are missing, it creates a private
   `.venv` folder and installs them. This can take a few minutes and requires
   an internet connection. Leave the black terminal window open while you play.
4. The game opens in a separate window. Press **Esc** when you are finished.

The launcher is also useful if something goes wrong: it leaves the terminal
open after an error so you can read or copy the actual message.

### Manual setup

If you prefer the terminal, open PowerShell **in the `GraphicsAssignment`
folder** (File Explorer: open the folder, click the address bar, type `powershell`,
and press Enter), then run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py worms_garden_3d.py
```

If PowerShell says it cannot find `py`, install Python 3.10 or later from
[python.org](https://www.python.org/downloads/), enable **Add python.exe to
PATH**, close PowerShell, and try again. If it says `No module named pygame`,
make sure the virtual environment is activated (the prompt starts with
`(.venv)`) and run `py -m pip install -r requirements.txt`.

Run the numerical and game-rule tests:

```powershell
py -m unittest discover -s tests -v
```

The renderer benchmark compares a smaller and larger framebuffer and reports
the cold scene-build/render time separately from the cached steady-frame time:

```powershell
py worms_garden_3d.py --seed 23 --benchmark 20
```

For repeatable screenshots, use a fixed seed:

```powershell
py worms_garden_3d.py --seed 23 --screenshot screenshots/gameplay.png --frames 1
py worms_garden_3d.py --seed 23 --no-fog --screenshot screenshots/fog_off.png --frames 1
py worms_garden_3d.py --seed 23 --orthographic --screenshot screenshots/orthographic.png --frames 1
py worms_garden_3d.py --seed 23 --no-minimap --screenshot screenshots/minimap_off.png --frames 1
```

## Controls

| Input | Action |
|---|---|
| W/A/S/D or arrow keys | Move through the maze |
| Space | Jump (0.48 seconds; 0.65-second cooldown) |
| P | Switch perspective/orthographic projection |
| Q / E | Orbit the camera |
| Mouse wheel | Zoom the overview camera |
| F | Switch between the full overhead view and a closer overhead view of the person |
| G | Toggle distance fog (graphics extension) |
| M | Toggle the maze minimap (gameplay/UI extension) |
| Esc | Open/close the pause menu |

### First time playing

Use **W/A/S/D** to leave the green entrance and travel the corridors. Arrow
keys work too. Turn by changing direction at an opening; walls block movement.
Collect the four red apples. Jump with **Space** to clear a blue water hazard
or avoid a bird. Once the HUD says all four apples are collected, travel to the
gold exit at the far end of the maze to start the next level. Birds and maze
layouts change between levels.

The overhead view is designed to show the whole maze. Press **F**
for a closer, higher camera view centered on the person. To center that closer
view somewhere else, toggle **F** back to the full view and press **F** again.
This keeps the software renderer responsive instead of rebuilding the entire
maze every frame while the camera follows the character.

The view uses filtered texture sampling and a steady 30-frame-per-second cap
to reduce flicker and uneven movement. Each new level builds another maze from
the random generator; `--seed 23` makes the sequence reproducible for testing,
but later levels in that sequence still get new layouts.

You can change the view while playing: press **P** to switch projection, **Q**
or **E** to orbit, and use the mouse wheel to zoom. **G** toggles distance fog;
**M** hides or shows the minimap. Press **Esc** or click **Menu** to pause and
view the controls. Choose **Resume** to continue or **Exit Game** to close the
game. The top HUD shows your level, apple count, score, view settings, and
renderer time.

Birds fly above the floor; jumping high enough avoids them. Water resets the
person unless they are high in a jump. Collect all four apples, then reach the gold
exit to start the next maze. A collision with a hazard costs score/time rather
than ending the run.

## How the code is organized

- [`worms_garden_3d.py`](worms_garden_3d.py) contains the game and software
  renderer. `generate_maze()` ports the starter's randomized depth-first
  backtracker. `cell_center()` maps a `(column, row)` cell to `(X, Y, Z)` in
  one-world-unit cells. `GardenGame._build_maze_scene()` turns reciprocal maze
  wall flags into reusable 3D box meshes.
- `MeshBuilder`, `box_mesh()`, and `sphere_mesh()` define triangle geometry and
  per-face UV coordinates. `Instance.model_matrix()` combines scale, Y
  rotation, and translation into a 4x4 object transform.
- `look_at()` builds the camera's view matrix. `project_point()` is a small
  testable projection helper; the renderer applies the corresponding
  perspective or orthographic mapping to each camera-space vertex.
- `SoftwareRenderer.render()` transforms mesh vertices to world and camera
  coordinates, removes back-facing surfaces, clips triangles against the near
  plane, shades them, and fills the color/depth buffers. `_rasterize()` uses
  barycentric weights to interpolate depth and UV coordinates per pixel.
  Perspective-correct interpolation is used in perspective mode.
- `make_texture()` uses Pillow to generate repeatable grass and stone images.
  The images are sampled by the triangle rasterizer; there are no downloaded
  textures or model files.
- `GardenGame._update()` handles movement, wall collision, jumping, enemy
  navigation, apple/hazard collision, particles, and level transitions.
  `_static_scene()` holds the maze and floor; `_dynamic_scene()` builds the
  animated person, apples, birds, and particles. A stationary camera caches the
  static color/depth buffers, so moving objects do not require re-rendering the
  maze every frame.
- `GardenGame._draw_hud()` draws readable Pygame text after the 3D framebuffer.
  `_draw_minimap()` draws the optional top-down map over that HUD.

## Assignment evidence

| Handbook requirement | Where to see it |
|---|---|
| 3D ground, walls, person, apples, birds, water, start/finish | `GardenGame._static_scene()` and `_dynamic_scene()` |
| Movable camera; perspective and orthographic modes | `GardenGame._camera()`, P and Q/E/F/wheel controls |
| Correct triangle occlusion | `SoftwareRenderer._rasterize()` depth comparison; unit test |
| Ambient + diffuse light and Pillow textures | `SoftwareRenderer.render()`, `make_texture()` |
| Procedural maze, collision, jump, hazards, collection, score, levels | `generate_maze()`, `GardenGame._update()` |
| 3D animation and particles | bobbing apples, flapping birds, `_burst()` |
| Extension 1 (graphics) | G toggles distance fog, applied to per-pixel depth |
| Extension 2 (separate feature) | M toggles a live minimap with player, exit, apples, holes, birds |
| Numerical tests | `tests/test_game.py` |
| Resize and performance evidence | resizable window and `--benchmark` command |
| Source from the supplied starter | `reference/Start2Dto3D.py` |

## Submission notes and external material

`reference/Start2Dto3D.py` is the supplied starter source extracted from
`Start2Dto3D.docx`; the 3D implementation is a separate file. All textures are
generated by this project, and it uses no external models, game engine, or
third-party renderer. The accompanying technical report and screenshots are in
`reports/` and `screenshots/`.

The project and report were prepared with AI assistance. Review the
implementation, complete the demonstration recording, and follow the course's
rules for disclosure and individual work before submitting.

The report PDF is already included. To rebuild it from the evidence images,
install ReportLab separately (`py -m pip install reportlab`) and run
`py reports/build_report.py`; ReportLab is not needed to play the game.

## Submission checklist

- [x] Python game source and generated texture assets
- [x] README with setup, exact run/test/benchmark commands, controls, versions
- [x] 6–10 page technical report with diagrams, equations, test/performance
  results, and extension explanation
- [x] Screenshots showing gameplay, projection mode, and extension comparisons
- [x] Small numerical/gameplay test suite
- [ ] Record and add a 2–4 minute live demonstration using
  [`reports/DEMO_RECORDING_GUIDE.md`](reports/DEMO_RECORDING_GUIDE.md)
- [ ] Publish this folder to the student's GitHub repository named
  `GraphicsAssignment`
