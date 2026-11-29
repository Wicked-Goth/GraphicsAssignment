import math
import random
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worms_garden_3d import (  # noqa: E402
    COLS,
    DIRECTIONS,
    FINISH_CELL,
    ROWS,
    START_CELL,
    GardenGame,
    SoftwareRenderer,
    generate_maze,
    project_point,
    rotation_y,
    cell_center,
)


class KeyState:
    def __init__(self, *pressed):
        self.pressed = set(pressed)

    def __getitem__(self, key):
        return key in self.pressed


class GraphicsMathTests(unittest.TestCase):
    def test_y_rotation_preserves_length_and_rotates_x_into_negative_z(self):
        point = np.array([1.0, 0.0, 0.0, 1.0])
        rotated = rotation_y(math.pi / 2) @ point
        np.testing.assert_allclose(rotated[:3], [0.0, 0.0, -1.0], atol=1e-10)
        self.assertAlmostEqual(np.linalg.norm(rotated[:3]), 1.0)

    def test_projection_centers_forward_point_for_both_viewports(self):
        for width, height in ((800, 600), (1024, 512)):
            for perspective in (True, False):
                projected = project_point(
                    np.array([0.0, 0.0, 5.0]), width, height, perspective
                )
                self.assertIsNotNone(projected)
                np.testing.assert_allclose(projected[:2], [width / 2, height / 2])

    def test_point_behind_near_plane_is_not_projected(self):
        self.assertIsNone(
            project_point(np.array([0.0, 0.0, 0.01]), 800, 600, True)
        )

    def test_near_clipper_keeps_visible_portion_of_crossing_triangle(self):
        polygon = SoftwareRenderer.clip_near(
            [
                (np.array([-1.0, 0.0, 0.02]), np.array([0.0, 0.0])),
                (np.array([1.0, 0.0, 1.0]), np.array([1.0, 0.0])),
                (np.array([0.0, 1.0, 1.0]), np.array([0.5, 1.0])),
            ]
        )
        self.assertEqual(len(polygon), 4)
        self.assertTrue(all(vertex[0][2] >= 0.08 - 1e-10 for vertex in polygon))

    def test_z_buffer_keeps_nearer_triangle_visible(self):
        color = np.zeros((12, 12, 3), dtype=np.uint8)
        depth = np.full((12, 12), np.inf)
        screen = np.array([[1, 1, 2], [10, 1, 2], [1, 10, 2]], dtype=float)
        uvs = np.zeros((3, 2))
        renderer = SoftwareRenderer({})
        renderer._rasterize(color, depth, screen, uvs, np.array([240, 20, 20]), None, True)
        far = screen.copy()
        far[:, 2] = 4
        renderer._rasterize(color, depth, far, uvs, np.array([10, 20, 240]), None, True)
        np.testing.assert_array_equal(color[3, 3], [240, 20, 20])
        self.assertLess(depth[3, 3], 3)


class MazeAndGameplayTests(unittest.TestCase):
    @staticmethod
    def maze_signature(maze):
        return tuple(
            tuple(tuple(cell["walls"][direction] for direction in DIRECTIONS) for cell in row)
            for row in maze
        )

    def test_maze_is_connected_and_wall_flags_are_reciprocal(self):
        maze = generate_maze(random.Random(27))
        visited = {START_CELL}
        pending = [START_CELL]
        while pending:
            x, row = pending.pop()
            for direction, (dx, dy, opposite) in DIRECTIONS.items():
                nx, ny = x + dx, row + dy
                if 0 <= nx < COLS and 0 <= ny < ROWS:
                    self.assertEqual(
                        maze[row][x]["walls"][direction],
                        maze[ny][nx]["walls"][opposite],
                    )
                    if not maze[row][x]["walls"][direction] and (nx, ny) not in visited:
                        visited.add((nx, ny))
                        pending.append((nx, ny))
        self.assertEqual(len(visited), COLS * ROWS)
        self.assertFalse(maze[START_CELL[1]][START_CELL[0]]["walls"]["W"])
        self.assertFalse(maze[FINISH_CELL[1]][FINISH_CELL[0]]["walls"]["E"])

    def test_wall_collision_blocks_solid_edge_but_not_start_corridor(self):
        game = GardenGame(seed=7)
        self.assertFalse(game._wall_collision(0.5, START_CELL[1] + 0.5))
        self.assertTrue(game._wall_collision(0.0, 0.5))
        self.assertFalse(game._wall_collision(0.5, START_CELL[1] + 0.5))

    def test_every_level_has_required_collectibles_and_hazards(self):
        game = GardenGame(seed=9)
        self.assertEqual(len(game.apples), 4)
        self.assertEqual(len(game.holes), 9)
        self.assertTrue(game.apples.isdisjoint(game.holes))

    def test_next_level_generates_a_different_maze(self):
        game = GardenGame(seed=14)
        first_maze = self.maze_signature(game.maze)
        game.apples.clear()
        game.position = cell_center(FINISH_CELL)
        game._update(0.01, KeyState())
        self.assertEqual(game.level, 2)
        self.assertNotEqual(first_maze, self.maze_signature(game.maze))

    def test_focus_camera_is_above_the_person_and_tracks_no_side_view(self):
        game = GardenGame(seed=12)
        game.focus_camera = True
        game.camera_focus = game.position.copy()
        eye, target = game._camera()
        offset = eye - target
        self.assertGreater(offset[1], np.linalg.norm(offset[[0, 2]]))
        self.assertTrue(any(i.mesh is game.person_torso_mesh for i in game._dynamic_scene(0)))

    def test_framebuffer_resizes_without_changing_scene_rules(self):
        game = GardenGame(seed=11)
        first, _ = game.render_frame((320, 240))
        second, _ = game.render_frame((480, 270))
        self.assertEqual(first.shape, (240, 320, 3))
        self.assertEqual(second.shape, (270, 480, 3))
        self.assertEqual(len(game.apples), 4)

    def test_collecting_apple_scores_and_reaching_unlocked_exit_advances_level(self):
        game = GardenGame(seed=14)
        apple = next(iter(game.apples))
        game.position = cell_center(apple)
        game._update(0.01, KeyState())
        self.assertNotIn(apple, game.apples)
        self.assertEqual(game.score, 100)

        game.apples.clear()
        game.position = cell_center(FINISH_CELL)
        game._update(0.01, KeyState())
        self.assertEqual(game.level, 2)
        self.assertEqual(game.score, 350)

    def test_jump_clears_water_but_grounded_contact_resets_to_start(self):
        game = GardenGame(seed=15)
        hole = next(iter(game.holes))
        game.position = cell_center(hole)
        game.jump_elapsed = 0.24
        game._update(0.01, KeyState())
        np.testing.assert_allclose(game.position, cell_center(hole))

        game.jump_elapsed = 1.0
        game._update(0.01, KeyState())
        np.testing.assert_allclose(game.position, cell_center(START_CELL))


if __name__ == "__main__":
    unittest.main()
