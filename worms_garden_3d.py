"""A small, inspectable 3D software-rendered maze game.

The renderer deliberately uses NumPy for transformations, projection, triangle
rasterization, lighting, and the depth buffer. Pygame handles the window,
input, timing, and HUD; Pillow creates the repeatable procedural textures.
"""

from __future__ import annotations

import argparse
import math
import random
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pygame
from PIL import Image, ImageDraw


COLS, ROWS = 23, 15
CELL_SIZE = 1.0
WALL_THICKNESS = 0.16
WALL_HEIGHT = 0.72
PLAYER_RADIUS = 0.22
PLAYER_SPEED = 4.6
HOLE_COUNT = 9
APPLE_COUNT = 4
START_CELL = (0, ROWS // 2)
FINISH_CELL = (COLS - 1, ROWS // 2)
DIRECTIONS = {
    "N": (0, -1, "S"),
    "E": (1, 0, "W"),
    "S": (0, 1, "N"),
    "W": (-1, 0, "E"),
}
ROOT = Path(__file__).resolve().parent
ASSET_DIR = ROOT / "assets"
TEXTURE_PATH = ASSET_DIR / "garden_texture.png"


def rotation_y(angle: float) -> np.ndarray:
    """Return a homogeneous matrix rotating a point around the world Y axis."""
    c, s = math.cos(angle), math.sin(angle)
    return np.array(
        [[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]],
        dtype=np.float64,
    )


def rotation_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array(
        [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
        dtype=np.float64,
    )


def translation_matrix(position: np.ndarray) -> np.ndarray:
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, 3] = position
    return matrix


def scale_matrix(scale: np.ndarray) -> np.ndarray:
    matrix = np.eye(4, dtype=np.float64)
    matrix[0, 0], matrix[1, 1], matrix[2, 2] = scale
    return matrix


def look_at(eye: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Build a view matrix whose camera looks along its positive Z axis."""
    forward = target - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.array([0.0, 1.0, 0.0]))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    view = np.eye(4, dtype=np.float64)
    view[:3, :3] = np.stack((right, up, forward))
    view[:3, 3] = -view[:3, :3] @ eye
    return view


def project_point(
    point: np.ndarray, width: int, height: int, perspective: bool, fov: float = 65.0
) -> np.ndarray | None:
    """Project a camera-space point; return pixel x, pixel y, and depth."""
    x, y, z = point
    if z <= 0.08:
        return None
    aspect = width / height
    if perspective:
        focal = 1.0 / math.tan(math.radians(fov) / 2.0)
        ndc_x = (x * focal / aspect) / z
        ndc_y = (y * focal) / z
    else:
        scale = 1.0 / 12.0
        ndc_x, ndc_y = x * scale / aspect, y * scale
    return np.array(
        [(ndc_x + 1.0) * width * 0.5, (1.0 - ndc_y) * height * 0.5, z]
    )


def cell_center(cell: tuple[int, int]) -> np.ndarray:
    """Convert a maze column/row into an X,Y,Z world-space center."""
    x, row = cell
    return np.array([x + 0.5, 0.0, row + 0.5], dtype=np.float64)


def generate_maze(rng: random.Random) -> list[list[dict[str, object]]]:
    """Create a connected backtracking maze with the original entrance/exit."""
    maze = [
        [{"walls": {key: True for key in DIRECTIONS}, "visited": False} for _ in range(COLS)]
        for _ in range(ROWS)
    ]
    x, row = START_CELL
    maze[row][x]["visited"] = True
    stack = [(x, row)]
    while stack:
        x, row = stack[-1]
        options = []
        for direction, (dx, dy, opposite) in DIRECTIONS.items():
            nx, ny = x + dx, row + dy
            if 0 <= nx < COLS and 0 <= ny < ROWS and not maze[ny][nx]["visited"]:
                options.append((nx, ny, direction, opposite))
        if not options:
            stack.pop()
            continue
        nx, ny, direction, opposite = rng.choice(options)
        maze[row][x]["walls"][direction] = False
        maze[ny][nx]["walls"][opposite] = False
        maze[ny][nx]["visited"] = True
        stack.append((nx, ny))
    maze[START_CELL[1]][START_CELL[0]]["walls"]["W"] = False
    maze[FINISH_CELL[1]][FINISH_CELL[0]]["walls"]["E"] = False
    return maze


def make_texture(
    path: Path = TEXTURE_PATH, seed: int = 12, stone: bool = False
) -> Image.Image:
    """Use Pillow to create a repeatable grass or stone texture without external art."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    image = Image.new("RGB", (128, 128), (104, 104, 96) if stone else (53, 105, 61))
    draw = ImageDraw.Draw(image)
    if stone:
        for row in range(4):
            offset = 16 if row % 2 else 0
            for col in range(4):
                x, y = col * 32 - offset, row * 32
                shade = rng.randrange(88, 137)
                draw.rectangle((x, y, x + 31, y + 31), fill=(shade, shade, shade - 5))
                draw.line((x, y, x + 31, y), fill=(66, 70, 67), width=2)
            draw.line((0, row * 32, 127, row * 32), fill=(66, 70, 67), width=2)
    else:
        for _ in range(1500):
            x, y = rng.randrange(128), rng.randrange(128)
            color = rng.choice(
                [(40, 88, 49), (65, 123, 65), (83, 137, 72), (46, 99, 57)]
            )
            draw.line((x, y, x + rng.randrange(-2, 3), y - rng.randrange(2, 7)), fill=color)
    image.save(path)
    return image


@dataclass
class Mesh:
    vertices: np.ndarray
    triangles: np.ndarray
    colors: np.ndarray
    uvs: np.ndarray
    materials: list[str | None]


@dataclass
class Instance:
    mesh: Mesh
    position: np.ndarray
    scale: np.ndarray
    angle: float = 0.0
    angle_z: float = 0.0

    def model_matrix(self) -> np.ndarray:
        return (
            translation_matrix(self.position)
            @ rotation_y(self.angle)
            @ rotation_z(self.angle_z)
            @ scale_matrix(self.scale)
        )


class MeshBuilder:
    """Collect triangle data while keeping UVs and material labels per triangle."""

    def __init__(self) -> None:
        self.vertices: list[list[float]] = []
        self.triangles: list[list[int]] = []
        self.colors: list[tuple[int, int, int]] = []
        self.uvs: list[list[list[float]]] = []
        self.materials: list[str | None] = []

    def quad(
        self,
        points: list[tuple[float, float, float]],
        color: tuple[int, int, int],
        material: str | None = None,
    ) -> None:
        start = len(self.vertices)
        self.vertices.extend(points)
        uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for indices in ((0, 1, 2), (0, 2, 3)):
            self.triangles.append([start + i for i in indices])
            self.colors.append(color)
            self.uvs.append([uv[i] for i in indices])
            self.materials.append(material)

    def build(self) -> Mesh:
        return Mesh(
            np.asarray(self.vertices, dtype=np.float64),
            np.asarray(self.triangles, dtype=np.int32),
            np.asarray(self.colors, dtype=np.float64),
            np.asarray(self.uvs, dtype=np.float64),
            self.materials,
        )


def box_mesh(color: tuple[int, int, int], material: str | None = None) -> Mesh:
    """Make a cube from six textured quads, then triangulate each quad."""
    builder = MeshBuilder()
    p = [
        (-0.5, -0.5, -0.5), (0.5, -0.5, -0.5),
        (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5),
        (-0.5, -0.5, 0.5), (0.5, -0.5, 0.5),
        (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5),
    ]
    for face in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3),
                 (1, 2, 6, 5), (0, 1, 5, 4), (3, 7, 6, 2)):
        builder.quad([p[i] for i in face], color, material)
    return builder.build()


def sphere_mesh(
    color: tuple[int, int, int], segments: int = 8, rings: int = 6
) -> Mesh:
    """Build a low-polygon UV sphere for the worm, apples, and birds."""
    builder = MeshBuilder()
    vertices = []
    for ring in range(rings + 1):
        phi = math.pi * ring / rings
        for segment in range(segments + 1):
            theta = 2 * math.pi * segment / segments
            vertices.append(
                (math.sin(phi) * math.cos(theta), math.cos(phi),
                 math.sin(phi) * math.sin(theta))
            )
    for ring in range(rings):
        for segment in range(segments):
            a = ring * (segments + 1) + segment
            b, c, d = a + 1, a + segments + 1, a + segments + 2
            for triangle in ((a, b, c), (b, d, c)):
                builder.triangles.append(list(triangle))
                builder.colors.append(color)
                builder.uvs.append([(0, 0), (0, 0), (0, 0)])
                builder.materials.append(None)
    builder.vertices = vertices
    return builder.build()


class SoftwareRenderer:
    """Near-clipped, lit triangle renderer with a per-pixel Z-buffer."""

    def __init__(self, textures: dict[str, np.ndarray]) -> None:
        self.textures = textures
        self.fog_enabled = True
        self.perspective = True
        self.last_depth_buffer: np.ndarray | None = None
        self.light = np.array([-0.4, 1.0, -0.35], dtype=np.float64)
        self.light /= np.linalg.norm(self.light)

    @staticmethod
    def clip_near(
        vertices: list[tuple[np.ndarray, np.ndarray]], near: float = 0.08
    ) -> list[tuple[np.ndarray, np.ndarray]]:
        """Clip a camera-space triangle against the near plane, interpolating UVs."""
        output = []
        for current, following in zip(vertices, vertices[1:] + vertices[:1]):
            inside_a, inside_b = current[0][2] >= near, following[0][2] >= near
            if inside_a:
                output.append(current)
            if inside_a != inside_b:
                t = (near - current[0][2]) / (following[0][2] - current[0][2])
                point = current[0] + t * (following[0] - current[0])
                uv = current[1] + t * (following[1] - current[1])
                output.append((point, uv))
        return output

    def render(
        self,
        instances: list[Instance],
        eye: np.ndarray,
        target: np.ndarray,
        size: tuple[int, int],
        ortho_height: float = 24.0,
        base_buffers: tuple[np.ndarray, np.ndarray] | None = None,
    ) -> np.ndarray:
        width, height = size
        if base_buffers is None:
            color_buffer = np.empty((height, width, 3), dtype=np.uint8)
            color_buffer[:] = (105, 161, 181)
            depth_buffer = np.full((height, width), np.inf, dtype=np.float64)
        else:
            color_buffer, depth_buffer = (
                base_buffers[0].copy(),
                base_buffers[1].copy(),
            )
        view = look_at(eye, target)
        focal = 1.0 / math.tan(math.radians(65.0) / 2.0)
        aspect = width / height

        def project(point: np.ndarray) -> np.ndarray:
            if self.perspective:
                ndc_x, ndc_y = (point[0] * focal / aspect) / point[2], (
                    point[1] * focal
                ) / point[2]
            else:
                ndc_x, ndc_y = point[0] / (ortho_height * aspect / 2), (
                    point[1] / (ortho_height / 2)
                )
            return np.array(
                [(ndc_x + 1) * width / 2, (1 - ndc_y) * height / 2, point[2]]
            )

        for instance in instances:
            model = instance.model_matrix()
            center_camera = (view @ np.append(instance.position, 1.0))[:3]
            radius = float(np.linalg.norm(instance.scale) * 0.5)
            if center_camera[2] + radius < 0.08 or center_camera[2] - radius > 52.0:
                continue
            if self.perspective:
                half_height = max(center_camera[2], 0.08) / focal
                half_width = half_height * aspect
            else:
                half_height, half_width = ortho_height / 2, ortho_height * aspect / 2
            if (
                abs(center_camera[0]) > half_width + radius
                or abs(center_camera[1]) > half_height + radius
            ):
                continue
            world_h = (model @ np.column_stack(
                (instance.mesh.vertices, np.ones(len(instance.mesh.vertices)))
            ).T).T
            world = world_h[:, :3]
            camera = (view @ world_h.T).T[:, :3]
            for face_index, face in enumerate(instance.mesh.triangles):
                world_tri = world[face]
                edge_a = world_tri[1] - world_tri[0]
                edge_b = world_tri[2] - world_tri[0]
                normal = np.array(
                    [
                        edge_a[1] * edge_b[2] - edge_a[2] * edge_b[1],
                        edge_a[2] * edge_b[0] - edge_a[0] * edge_b[2],
                        edge_a[0] * edge_b[1] - edge_a[1] * edge_b[0],
                    ]
                )
                normal_len = math.sqrt(float(np.dot(normal, normal)))
                if normal_len < 1e-10:
                    continue
                normal /= normal_len
                if np.dot(normal, eye - world_tri.mean(axis=0)) <= 0:
                    continue
                illumination = 0.34 + 0.66 * max(0.0, float(np.dot(normal, self.light)))
                base_color = instance.mesh.colors[face_index] * illumination
                uv_tri = instance.mesh.uvs[face_index]
                clipped = self.clip_near(
                    [(camera[index], uv_tri[i]) for i, index in enumerate(face)]
                )
                if len(clipped) < 3:
                    continue
                for i in range(1, len(clipped) - 1):
                    tri = [clipped[0], clipped[i], clipped[i + 1]]
                    screen = np.asarray([project(vertex[0]) for vertex in tri])
                    self._rasterize(
                        color_buffer,
                        depth_buffer,
                        screen,
                        np.asarray([vertex[1] for vertex in tri]),
                        base_color,
                        self.textures.get(instance.mesh.materials[face_index] or ""),
                        self.perspective,
                    )
        self.last_depth_buffer = depth_buffer
        return color_buffer

    def _rasterize(
        self,
        color_buffer: np.ndarray,
        depth_buffer: np.ndarray,
        screen: np.ndarray,
        uvs: np.ndarray,
        color: np.ndarray,
        texture: np.ndarray | None,
        perspective: bool,
    ) -> None:
        height, width = depth_buffer.shape
        x0 = max(0, int(np.floor(np.min(screen[:, 0]))))
        x1 = min(width - 1, int(np.ceil(np.max(screen[:, 0]))))
        y0 = max(0, int(np.floor(np.min(screen[:, 1]))))
        y1 = min(height - 1, int(np.ceil(np.max(screen[:, 1]))))
        if x0 > x1 or y0 > y1:
            return
        ax, ay = screen[0, :2]
        bx, by = screen[1, :2]
        cx, cy = screen[2, :2]
        denominator = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(denominator) < 1e-8:
            return
        xs = np.arange(x0, x1 + 1, dtype=np.float64)[None, :] + 0.5
        ys = np.arange(y0, y1 + 1, dtype=np.float64)[:, None] + 0.5
        a = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / denominator
        b = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / denominator
        c = 1.0 - a - b
        inside = (a >= -1e-8) & (b >= -1e-8) & (c >= -1e-8)
        inverse_z = a / screen[0, 2] + b / screen[1, 2] + c / screen[2, 2]
        z = (
            1.0 / np.maximum(inverse_z, 1e-12)
            if perspective
            else a * screen[0, 2] + b * screen[1, 2] + c * screen[2, 2]
        )
        region_depth = depth_buffer[y0:y1 + 1, x0:x1 + 1]
        visible = inside & (z < region_depth)
        if not np.any(visible):
            return
        if texture is None:
            pixels = np.broadcast_to(color, (*z.shape, 3)).copy()
        else:
            if perspective:
                uv = (
                    a[..., None] * uvs[0] / screen[0, 2]
                    + b[..., None] * uvs[1] / screen[1, 2]
                    + c[..., None] * uvs[2] / screen[2, 2]
                ) / inverse_z[..., None]
            else:
                uv = a[..., None] * uvs[0] + b[..., None] * uvs[1] + c[..., None] * uvs[2]
            tex_x = np.mod(uv[..., 0], 1.0) * texture.shape[1]
            tex_y = np.mod(uv[..., 1], 1.0) * texture.shape[0]
            tex_x0 = np.floor(tex_x).astype(int)
            tex_y0 = np.floor(tex_y).astype(int)
            blend_x, blend_y = tex_x - tex_x0, tex_y - tex_y0
            tex_x1 = (tex_x0 + 1) % texture.shape[1]
            tex_y1 = (tex_y0 + 1) % texture.shape[0]
            top = (
                texture[tex_y0, tex_x0] * (1.0 - blend_x[..., None])
                + texture[tex_y0, tex_x1] * blend_x[..., None]
            )
            bottom = (
                texture[tex_y1, tex_x0] * (1.0 - blend_x[..., None])
                + texture[tex_y1, tex_x1] * blend_x[..., None]
            )
            pixels = (
                top * (1.0 - blend_y[..., None]) + bottom * blend_y[..., None]
            ).astype(np.float64) * (color / 180.0)
        if self.fog_enabled:
            fog = np.clip((z - 28.0) / 55.0, 0.0, 0.58)
            pixels = pixels * (1.0 - fog[..., None]) + np.array(
                [105, 161, 181]
            ) * fog[..., None]
        pixels = np.clip(pixels, 0, 255).astype(np.uint8)
        region_depth[visible] = z[visible]
        color_buffer[y0:y1 + 1, x0:x1 + 1][visible] = pixels[visible]


class GardenGame:
    """Own game rules, scene construction, controls, rendering, and HUD."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.level = 1
        self.score = 0
        self.started_at = time.perf_counter()
        self.last_level_at = self.started_at
        self.scene_revision = 0
        self._cached_scene_key: tuple[object, ...] | None = None
        self._cached_frame: np.ndarray | None = None
        self._cached_depth: np.ndarray | None = None
        self.maze: list[list[dict[str, object]]] = []
        self.holes: set[tuple[int, int]] = set()
        self.apples: set[tuple[int, int]] = set()
        self.enemies: list[dict[str, object]] = []
        self.particles: list[dict[str, object]] = []
        self.position = cell_center(START_CELL)
        self.jump_elapsed = 2.0
        self.jump_cooldown = 0.0
        self.camera_angle = 0.34
        self.camera_distance = 23.0
        self.focus_camera = False
        self.camera_focus = self.position.copy()
        self.player_angle = 0.0
        self.walk_phase = 0.0
        self.is_walking = False
        self.minimap_enabled = True
        self.paused = False
        self.screen_size = (1000, 720)
        self.maze_instances: list[Instance] = []
        garden_texture = np.asarray(make_texture(), dtype=np.uint8)
        stone_texture = np.asarray(
            make_texture(ASSET_DIR / "stone_texture.png", 33, stone=True), dtype=np.uint8
        )
        self.renderer = SoftwareRenderer(
            {"garden": garden_texture, "stone": stone_texture}
        )
        self.renderer.fog_enabled = True
        self.person_torso_mesh = box_mesh((53, 144, 177))
        self.person_shirt_mesh = box_mesh((234, 176, 75))
        self.person_arm_mesh = box_mesh((45, 122, 160))
        self.person_leg_mesh = box_mesh((55, 66, 104))
        self.person_shoe_mesh = box_mesh((67, 45, 37))
        self.person_hair_mesh = box_mesh((75, 48, 34))
        self.person_skin_mesh = sphere_mesh((226, 174, 133), 6, 4)
        self.person_eye_mesh = sphere_mesh((35, 38, 40), 5, 3)
        self.apple_mesh = sphere_mesh((237, 68, 51), 6, 4)
        self.bird_mesh = sphere_mesh((39, 43, 53), 6, 4)
        self.gold_mesh = sphere_mesh((250, 190, 48), 7, 5)
        self.wall_mesh = box_mesh((171, 160, 130), "stone")
        self.marker_mesh = box_mesh((52, 209, 113))
        self.water_mesh = box_mesh((27, 119, 170))
        self.wing_mesh = box_mesh((67, 75, 88))
        self.particle_meshes: dict[tuple[int, int, int], Mesh] = {}
        self.ground_mesh = MeshBuilder()
        self.ground_mesh.quad(
            [(0, -0.12, 0), (0, -0.12, ROWS),
             (COLS, -0.12, ROWS), (COLS, -0.12, 0)],
            (171, 195, 145),
            "garden",
        )
        self.ground_mesh.uvs[0] = [[0, 0], [0, ROWS], [COLS, ROWS]]
        self.ground_mesh.uvs[1] = [[0, 0], [COLS, ROWS], [COLS, 0]]
        self.ground_mesh = self.ground_mesh.build()
        self._start_level()

    def _start_level(self) -> None:
        self.scene_revision += 1
        self.maze = generate_maze(self.rng)
        self.position = cell_center(START_CELL)
        candidates = [
            (x, row)
            for row in range(ROWS)
            for x in range(COLS)
            if (x, row) not in (START_CELL, FINISH_CELL)
        ]
        self.rng.shuffle(candidates)
        self.holes = set(candidates[:HOLE_COUNT])
        available = [cell for cell in candidates if cell not in self.holes]
        self.apples = set(available[:APPLE_COUNT])
        bird_cells = [
            cell for cell in candidates if cell not in self.holes and cell not in self.apples
        ]
        self.rng.shuffle(bird_cells)
        self.enemies = [
            {
                "cell": cell,
                "target": self.rng.choice(self._neighbors(cell)),
                "position": cell_center(cell),
                "phase": self.rng.random() * math.tau,
                "speed": 0.42 + self.rng.random() * 0.12,
            }
            for cell in bird_cells[: min(2 + self.level, 8)]
            if self._neighbors(cell)
        ]
        self._build_maze_scene()

    def _neighbors(self, cell: tuple[int, int]) -> list[tuple[int, int]]:
        x, row = cell
        result = []
        walls = self.maze[row][x]["walls"]
        for direction, (dx, dy, _) in DIRECTIONS.items():
            nx, ny = x + dx, row + dy
            if 0 <= nx < COLS and 0 <= ny < ROWS and not walls[direction]:
                result.append((nx, ny))
        return result

    def _build_maze_scene(self) -> None:
        self.maze_instances = []
        # A top or left wall is stored once; the far border closes the outer edge.
        for row in range(ROWS):
            for x in range(COLS):
                walls = self.maze[row][x]["walls"]
                if walls["N"]:
                    self.maze_instances.append(
                        Instance(self.wall_mesh, np.array([x + 0.5, WALL_HEIGHT / 2, row]),
                                 np.array([1.0, WALL_HEIGHT, WALL_THICKNESS]))
                    )
                if walls["W"]:
                    self.maze_instances.append(
                        Instance(self.wall_mesh, np.array([x, WALL_HEIGHT / 2, row + 0.5]),
                                 np.array([WALL_THICKNESS, WALL_HEIGHT, 1.0]))
                    )
                if row == ROWS - 1 and walls["S"]:
                    self.maze_instances.append(
                        Instance(self.wall_mesh,
                                 np.array([x + 0.5, WALL_HEIGHT / 2, ROWS]),
                                 np.array([1.0, WALL_HEIGHT, WALL_THICKNESS]))
                    )
                if x == COLS - 1 and walls["E"]:
                    self.maze_instances.append(
                        Instance(self.wall_mesh,
                                 np.array([COLS, WALL_HEIGHT / 2, row + 0.5]),
                                 np.array([WALL_THICKNESS, WALL_HEIGHT, 1.0]))
                    )

    def _wall_collision(self, x: float, z: float) -> bool:
        """Test the player's circular footprint against maze-wall rectangles."""
        radius = PLAYER_RADIUS
        for wall in self.maze_instances:
            half_x, half_z = wall.scale[0] / 2, wall.scale[2] / 2
            closest_x = min(max(x, wall.position[0] - half_x), wall.position[0] + half_x)
            closest_z = min(max(z, wall.position[2] - half_z), wall.position[2] + half_z)
            if (x - closest_x) ** 2 + (z - closest_z) ** 2 < radius * radius:
                return True
        return False

    def _jump_height(self) -> float:
        if self.jump_elapsed >= 1.50:
            return 0.0
        return 0.95 * math.sin(math.pi * self.jump_elapsed / 0.48)

    def _update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        self.jump_elapsed += dt
        self.jump_cooldown = max(0.0, self.jump_cooldown - dt)
        dx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        dz = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(
            keys[pygame.K_w] or keys[pygame.K_UP]
        )
        direction = np.array([dx, 0.0, dz], dtype=np.float64)
        length = np.linalg.norm(direction)
        previous_position = self.position.copy()
        if length:
            direction /= length
            self.player_angle = math.atan2(direction[0], direction[2])
            delta = direction * PLAYER_SPEED * dt
            next_x = self.position[0] + delta[0]
            if (
                PLAYER_RADIUS <= next_x <= COLS - PLAYER_RADIUS
                and not self._wall_collision(next_x, self.position[2])
            ):
                self.position[0] = next_x
            next_z = self.position[2] + delta[2]
            if (
                PLAYER_RADIUS <= next_z <= ROWS - PLAYER_RADIUS
                and not self._wall_collision(self.position[0], next_z)
            ):
                self.position[2] = next_z
        self.is_walking = np.linalg.norm(
            self.position[[0, 2]] - previous_position[[0, 2]]
        ) > 1e-6
        if self.is_walking:
            self.walk_phase += dt * 10

        for enemy in self.enemies:
            target = cell_center(enemy["target"])
            delta = target - enemy["position"]
            distance = np.linalg.norm(delta[[0, 2]])
            if distance < 0.025:
                enemy["position"] = target
                previous = enemy["cell"]
                enemy["cell"] = enemy["target"]
                options = [cell for cell in self._neighbors(enemy["cell"]) if cell != previous]
                if not options:
                    options = self._neighbors(enemy["cell"])
                if options:
                    enemy["target"] = self.rng.choice(options)
            elif distance:
                enemy["position"] += delta * (min(distance, enemy["speed"] * dt) / distance)
            enemy["phase"] += dt * 8

        for apple in tuple(self.apples):
            if np.linalg.norm(cell_center(apple)[[0, 2]] - self.position[[0, 2]]) < 0.34:
                self.apples.remove(apple)
                self.score += 100
                self._burst(cell_center(apple), (255, 190, 62))

        jump_height = self._jump_height()
        for hole in self.holes:
            if np.linalg.norm(cell_center(hole)[[0, 2]] - self.position[[0, 2]]) < 0.31:
                if jump_height < 0.5:
                    self.score = max(0, self.score - 20)
                    self.position = cell_center(START_CELL)
                    self._burst(cell_center(hole), (72, 185, 228))
                    break

        for enemy in self.enemies:
            distance = np.linalg.norm(enemy["position"][[0, 2]] - self.position[[0, 2]])
            if distance < 0.37 and jump_height < 0.68:
                self.position = cell_center(START_CELL)
                self._burst(self.position.copy(), (250, 94, 78))
                break

        self.particles = [
            p for p in self.particles if p["life"] > 0
        ]
        for particle in self.particles:
            particle["position"] += particle["velocity"] * dt
            particle["velocity"][1] -= 1.4 * dt
            particle["life"] -= dt
        player_cell = (int(self.position[0]), int(self.position[2]))
        if not self.apples and player_cell == FINISH_CELL:
            self.level += 1
            self.score += 250
            self.last_level_at = time.perf_counter()
            self._start_level()
    def _burst(self, position: np.ndarray, color: tuple[int, int, int]) -> None:
        for _ in range(16):
            angle = self.rng.random() * math.tau
            speed = self.rng.uniform(0.35, 1.2)
            self.particles.append(
                {
                    "position": position.copy() + np.array([0, 0.18, 0]),
                    "velocity": np.array(
                        [math.cos(angle) * speed, self.rng.uniform(0.5, 1.4),
                         math.sin(angle) * speed]
                    ),
                    "life": self.rng.uniform(0.35, 0.85),
                    "color": color,
                }
            )

    def _static_scene(self) -> list[Instance]:
        scene = list(self.maze_instances)
        scene.append(Instance(self.ground_mesh, np.zeros(3), np.ones(3)))

        for cell in self.holes:
            center = cell_center(cell)
            scene.append(
                Instance(self.water_mesh, center + np.array([0, -0.025, 0]),
                         np.array([0.68, 0.035, 0.68]))
            )
        start = cell_center(START_CELL)
        finish = cell_center(FINISH_CELL)
        scene.append(Instance(self.marker_mesh, start + np.array([0, 0.05, 0]),
                              np.array([0.25, 0.1, 0.25])))
        scene.append(Instance(self.gold_mesh, finish + np.array([0, 0.18, 0]),
                              np.array([0.32, 0.32, 0.32])))
        return scene

    def _dynamic_scene(self, now: float) -> list[Instance]:
        scene: list[Instance] = []
        for x, row in self.apples:
            center = cell_center((x, row)) + np.array([0, 0.16, 0])
            bob = math.sin(now * 3 + x) * 0.045
            scene.append(Instance(self.apple_mesh, center + np.array([0, bob, 0]),
                                  np.array([0.22, 0.27, 0.22])))
            scene.append(Instance(self.marker_mesh, center + np.array([0, 0.26, 0]),
                                  np.array([0.045, 0.14, 0.045])))
        jump = self._jump_height()
        stride = math.sin(self.walk_phase) * 0.48 if self.is_walking else 0.0
        bob = math.sin(self.walk_phase * 2.0) * 0.018 if self.is_walking else 0.0

        def person_offset(local: tuple[float, float, float]) -> np.ndarray:
            x, y, z = local
            cosine, sine = math.cos(self.player_angle), math.sin(self.player_angle)
            return self.position + np.array(
                [cosine * x + sine * z, y + jump, -sine * x + cosine * z]
            )

        yaw = self.player_angle
        scene.append(
            Instance(self.person_torso_mesh, person_offset((0, 0.55 + bob, 0)),
                     np.array([0.32, 0.42, 0.22]), yaw)
        )
        scene.append(
            Instance(self.person_shirt_mesh, person_offset((0, 0.64 + bob, 0.115)),
                     np.array([0.26, 0.075, 0.025]), yaw)
        )
        scene.append(
            Instance(self.person_skin_mesh, person_offset((0, 0.87 + bob, 0)),
                     np.array([0.16, 0.17, 0.15]), yaw)
        )
        scene.append(
            Instance(self.person_hair_mesh, person_offset((0, 0.99 + bob, -0.005)),
                     np.array([0.22, 0.055, 0.19]), yaw)
        )
        for side in (-1, 1):
            arm_swing = -side * stride * 0.55
            scene.append(
                Instance(
                    self.person_arm_mesh,
                    person_offset((side * (0.22 + abs(arm_swing) * 0.10),
                                   0.53 + bob, 0)),
                    np.array([0.105, 0.34, 0.12]),
                    yaw,
                    arm_swing,
                )
            )
            scene.append(
                Instance(
                    self.person_skin_mesh,
                    person_offset((side * (0.23 + abs(arm_swing) * 0.12),
                                   0.34 + bob, 0.01)),
                    np.array([0.085, 0.09, 0.085]),
                    yaw,
                )
            )
            leg_swing = side * stride * 0.55
            scene.append(
                Instance(
                    self.person_leg_mesh,
                    person_offset((side * 0.085, 0.22 + bob, leg_swing * 0.055)),
                    np.array([0.125, 0.36, 0.14]),
                    yaw,
                    leg_swing,
                )
            )
            scene.append(
                Instance(
                    self.person_shoe_mesh,
                    person_offset((side * 0.09, 0.055 + bob, 0.065 + leg_swing * 0.10)),
                    np.array([0.15, 0.095, 0.23]),
                    yaw,
                    leg_swing,
                )
            )
        for side in (-1, 1):
            scene.append(
                Instance(
                    self.person_eye_mesh,
                    person_offset((side * 0.047, 0.89 + bob, 0.133)),
                    np.array([0.028, 0.028, 0.025]),
                    yaw,
                )
            )
        for enemy in self.enemies:
            bob = 0.77 + math.sin(enemy["phase"]) * 0.045
            scene.append(Instance(self.bird_mesh, enemy["position"] + np.array([0, bob, 0]),
                                  np.array([0.34, 0.23, 0.25])))
            # Two narrow boxes make the birds' flapping wings visible in 3D.
            flap = math.sin(enemy["phase"]) * 0.42
            scene.append(Instance(self.wing_mesh, enemy["position"] + np.array([-0.21, bob + 0.07, 0]),
                                  np.array([0.25, 0.055, 0.38]), flap))
            scene.append(Instance(self.wing_mesh, enemy["position"] + np.array([0.21, bob + 0.07, 0]),
                                  np.array([0.25, 0.055, 0.38]), -flap))
        for particle in self.particles:
            color = particle["color"]
            mesh = self.particle_meshes.setdefault(
                color, sphere_mesh(color, 5, 3)
            )
            scene.append(
                Instance(
                    mesh,
                    particle["position"],
                    np.full(3, 0.06),
                )
            )
        return scene

    def _camera(self) -> tuple[np.ndarray, np.ndarray]:
        if self.focus_camera:
            target = self.camera_focus + np.array([0.0, 0.28, 0.0])
            distance, height = 4.3, 10.0
        else:
            target = np.array([COLS / 2, 0, ROWS / 2], dtype=np.float64)
            distance, height = self.camera_distance, 28.0
        eye = target + np.array(
            [math.sin(self.camera_angle) * distance, height,
             -math.cos(self.camera_angle) * distance]
        )
        return eye, target

    def render_frame(self, render_size: tuple[int, int]) -> tuple[np.ndarray, float]:
        eye, target = self._camera()
        cache_key = (
            self.scene_revision,
            render_size,
            tuple(np.round(eye, 4)),
            tuple(np.round(target, 4)),
            self.renderer.perspective,
            self.renderer.fog_enabled,
        )
        if cache_key != self._cached_scene_key:
            self._cached_frame = self.renderer.render(
                self._static_scene(), eye, target, render_size
            )
            self._cached_depth = self.renderer.last_depth_buffer
            self._cached_scene_key = cache_key
        start = time.perf_counter()
        frame = self.renderer.render(
            self._dynamic_scene(time.perf_counter()),
            eye,
            target,
            render_size,
            base_buffers=(self._cached_frame, self._cached_depth),
        )
        render_ms = (time.perf_counter() - start) * 1000
        return frame, render_ms

    def draw(self, screen: pygame.Surface, font: pygame.font.Font, small: pygame.font.Font) -> float:
        width, height = screen.get_size()
        self.screen_size = (width, height)
        render_size = (max(320, min(720, int(width * 0.42))),
                       max(240, min(520, int(height * 0.42))))
        frame, render_ms = self.render_frame(render_size)
        surface = pygame.surfarray.make_surface(np.transpose(frame, (1, 0, 2)))
        screen.blit(pygame.transform.smoothscale(surface, (width, height)), (0, 0))
        self._draw_hud(screen, font, small, render_ms)
        if self.paused:
            self._draw_pause_menu(screen, font, small)
        return render_ms

    def _draw_hud(
        self, screen: pygame.Surface, font: pygame.font.Font, small: pygame.font.Font,
        render_ms: float
    ) -> None:
        width, height = screen.get_size()
        panel = pygame.Surface((width, 88), pygame.SRCALPHA)
        panel.fill((10, 23, 31, 225))
        screen.blit(panel, (0, 0))
        pygame.draw.line(screen, (77, 208, 155), (0, 87), (width, 87), 2)
        elapsed = int(time.perf_counter() - self.last_level_at)
        mode = "PERSPECTIVE" if self.renderer.perspective else "ORTHOGRAPHIC"
        fog = "ON" if self.renderer.fog_enabled else "OFF"
        title = font.render("WORM'S GARDEN", True, (242, 239, 211))
        screen.blit(title, (18, 8))
        stats = [
            (f"LEVEL  {self.level}", (126, 222, 169)),
            (f"APPLES  {APPLE_COUNT-len(self.apples)}/{APPLE_COUNT}", (255, 190, 96)),
            (f"SCORE  {self.score}", (255, 225, 124)),
        ]
        x = title.get_width() + 42
        for label, color in stats:
            text = small.render(label, True, color)
            rect = pygame.Rect(x, 12, text.get_width() + 20, 28)
            pygame.draw.rect(screen, (28, 54, 57), rect, border_radius=8)
            screen.blit(text, (rect.x + 10, rect.y + 6))
            x = rect.right + 9
        details = small.render(
            f"{mode}   ·   FOG {fog}   ·   MAP {'ON' if self.minimap_enabled else 'OFF'}   ·   {elapsed:02d}s   ·   {render_ms:.1f} ms",
            True, (172, 210, 192)
        )
        screen.blit(details, (19, 51))
        pause_rect = self._pause_button_rect()
        pygame.draw.rect(screen, (34, 73, 68), pause_rect, border_radius=8)
        pygame.draw.rect(screen, (93, 192, 151), pause_rect, 1, border_radius=8)
        pause_label = small.render("Ⅱ  MENU [Esc]", True, (238, 244, 222))
        screen.blit(pause_label, pause_label.get_rect(center=pause_rect.center))
        hint = small.render("WASD move  ·  SPACE jump  ·  ESC pause", True, (226, 233, 215))
        screen.blit(hint, (16, height - 26))
        if self.minimap_enabled:
            self._draw_minimap(screen)

    def _pause_button_rect(self) -> pygame.Rect:
        width, _ = self.screen_size
        return pygame.Rect(width - 153, 13, 135, 32)

    def _draw_pause_menu(
        self, screen: pygame.Surface, font: pygame.font.Font, small: pygame.font.Font
    ) -> None:
        width, height = screen.get_size()
        shade = pygame.Surface((width, height), pygame.SRCALPHA)
        shade.fill((5, 12, 19, 185))
        screen.blit(shade, (0, 0))
        panel = pygame.Rect(0, 0, min(490, width - 32), min(500, height - 32))
        panel.center = (width // 2, height // 2)
        pygame.draw.rect(screen, (19, 38, 42), panel, border_radius=20)
        pygame.draw.rect(screen, (91, 190, 145), panel, 2, border_radius=20)
        heading = font.render("PAUSED", True, (249, 235, 182))
        screen.blit(heading, heading.get_rect(center=(panel.centerx, panel.y + 48)))
        subtitle = small.render("Take a breather, adventurer.", True, (180, 214, 194))
        screen.blit(subtitle, subtitle.get_rect(center=(panel.centerx, panel.y + 79)))

        controls = [
            ("MOVE", "W A S D  /  ARROW KEYS"),
            ("JUMP", "SPACE"),
            ("CAMERA", "Q / E ORBIT   ·   WHEEL ZOOM   ·   F FOCUS"),
            ("VIEW", "P PROJECTION   ·   G FOG   ·   M MINIMAP"),
        ]
        row_y = panel.y + 111
        for name, keys in controls:
            label = small.render(name, True, (127, 220, 167))
            value = small.render(keys, True, (234, 237, 218))
            screen.blit(label, (panel.x + 35, row_y))
            screen.blit(value, (panel.x + 135, row_y))
            row_y += 30

        button_w, button_h, gap = min(190, (panel.width - 76) // 2), 46, 16
        buttons_y = panel.bottom - 78
        self.resume_rect = pygame.Rect(panel.centerx - button_w - gap // 2, buttons_y, button_w, button_h)
        self.exit_rect = pygame.Rect(panel.centerx + gap // 2, buttons_y, button_w, button_h)
        for rect, label, fill, border in (
            (self.resume_rect, "RESUME  [ESC]", (42, 116, 79), (111, 226, 157)),
            (self.exit_rect, "EXIT GAME", (115, 55, 52), (223, 125, 102)),
        ):
            pygame.draw.rect(screen, fill, rect, border_radius=11)
            pygame.draw.rect(screen, border, rect, 1, border_radius=11)
            text = small.render(label, True, (250, 245, 224))
            screen.blit(text, text.get_rect(center=rect.center))

    def _draw_minimap(self, screen: pygame.Surface) -> None:
        cell = 4
        origin = (screen.get_width() - COLS * cell - 18, 88)
        box = pygame.Rect(origin[0] - 6, origin[1] - 6, COLS * cell + 12, ROWS * cell + 12)
        pygame.draw.rect(screen, (9, 20, 23), box, border_radius=5)
        pygame.draw.rect(screen, (138, 179, 152), box, 1, border_radius=5)
        for row in range(ROWS):
            for x in range(COLS):
                rect = pygame.Rect(origin[0] + x * cell, origin[1] + row * cell, cell - 1, cell - 1)
                pygame.draw.rect(screen, (75, 103, 79), rect)
        for x, row in self.holes:
            pygame.draw.circle(screen, (48, 147, 205),
                               (origin[0] + x * cell + 2, origin[1] + row * cell + 2), 1)
        for x, row in self.apples:
            pygame.draw.circle(screen, (251, 186, 57),
                               (origin[0] + x * cell + 2, origin[1] + row * cell + 2), 2)
        for enemy in self.enemies:
            p = enemy["position"]
            pygame.draw.circle(screen,
                               (245, 100, 91),
                               (origin[0] + int(p[0] * cell), origin[1] + int(p[2] * cell)), 2)
        pygame.draw.circle(
            screen, (120, 255, 136),
            (origin[0] + int(self.position[0] * cell),
             origin[1] + int(self.position[2] * cell)), 3
        )
        pygame.draw.circle(screen, (249, 239, 148),
                           (origin[0] + FINISH_CELL[0] * cell + 2,
                            origin[1] + FINISH_CELL[1] * cell + 2), 2)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if self.paused:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.paused = False
                return True
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if hasattr(self, "resume_rect") and self.resume_rect.collidepoint(event.pos):
                    self.paused = False
                elif hasattr(self, "exit_rect") and self.exit_rect.collidepoint(event.pos):
                    return False
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._pause_button_rect().collidepoint(event.pos):
                self.paused = True
                return True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.paused = True
            elif event.key == pygame.K_p:
                self.renderer.perspective = not self.renderer.perspective
            elif event.key == pygame.K_g:
                self.renderer.fog_enabled = not self.renderer.fog_enabled
            elif event.key == pygame.K_m:
                self.minimap_enabled = not self.minimap_enabled
            elif event.key == pygame.K_f:
                self.focus_camera = not self.focus_camera
                if self.focus_camera:
                    self.camera_focus = self.position.copy()
                    self.camera_angle = math.pi
            elif event.key == pygame.K_q:
                self.camera_angle -= 0.16
            elif event.key == pygame.K_e:
                self.camera_angle += 0.16
            elif event.key == pygame.K_SPACE and self.jump_cooldown <= 0:
                self.jump_elapsed = 0.0
                self.jump_cooldown = 0.65
        if event.type == pygame.MOUSEWHEEL:
            self.camera_distance = float(np.clip(self.camera_distance - event.y, 13, 34))
        return True


def run() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=None, help="reproduce a particular maze")
    parser.add_argument("--screenshot", type=Path, help="save a frame after the first draw")
    parser.add_argument("--frames", type=int, default=0, help="exit after this many frames")
    parser.add_argument("--benchmark", type=int, default=0, help="render N frames and print timing")
    parser.add_argument("--orthographic", action="store_true", help="start in orthographic mode")
    parser.add_argument("--no-fog", action="store_true", help="start with the fog extension disabled")
    parser.add_argument("--no-minimap", action="store_true", help="start without the minimap extension")
    parser.add_argument("--focus-camera", action="store_true", help="start focused on the worm")
    args = parser.parse_args()
    pygame.init()
    screen = pygame.display.set_mode((1000, 720), pygame.RESIZABLE)
    pygame.display.set_caption("Worm's Garden Adventure 3D")
    clock = pygame.time.Clock()
    game = GardenGame(args.seed)
    font = pygame.font.SysFont("segoeui", 20, bold=True)
    small = pygame.font.SysFont("segoeui", 14)
    game.renderer.perspective = not args.orthographic
    game.renderer.fog_enabled = not args.no_fog
    game.minimap_enabled = not args.no_minimap
    game.focus_camera = args.focus_camera
    if args.focus_camera:
        game.camera_focus = game.position.copy()
        game.camera_angle = math.pi

    if args.benchmark:
        for render_size in ((360, 260), (480, 345)):
            start = time.perf_counter()
            game.render_frame(render_size)
            cold_ms = (time.perf_counter() - start) * 1000
            timings = []
            for _ in range(args.benchmark):
                start = time.perf_counter()
                game.render_frame(render_size)
                timings.append((time.perf_counter() - start) * 1000)
            print(
                f"size={render_size[0]}x{render_size[1]} cold_ms={cold_ms:.2f} "
                f"steady_mean_ms={np.mean(timings):.2f} "
                f"steady_median_ms={np.median(timings):.2f}"
            )
        pygame.quit()
        return

    running, frames = True, 0
    while running:
        dt = min(clock.tick(30) / 1000.0, 0.05)
        for event in pygame.event.get():
            running = game.handle_event(event) and running
            if event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)
        if not game.paused:
            game._update(dt, pygame.key.get_pressed())
        game.draw(screen, font, small)
        pygame.display.flip()
        frames += 1
        if args.screenshot and frames == 1:
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(screen, args.screenshot)
        if args.frames and frames >= args.frames:
            running = False
    pygame.quit()


if __name__ == "__main__":
    run()
