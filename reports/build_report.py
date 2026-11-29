"""Build the course technical report PDF from the checked-in evidence images."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Flowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path(__file__).resolve().parent
SCREENSHOTS = ROOT / "screenshots"
OUTPUT = REPORTS / "technical_report.pdf"


class PipelineDiagram(Flowable):
    """Draw the coordinate conversion pipeline as a small vector diagram."""

    def __init__(self, labels: list[str], width: float = 500, height: float = 105):
        super().__init__()
        self.labels, self.width, self.height = labels, width, height

    def draw(self):
        c = self.canv
        count = len(self.labels)
        box_width = (self.width - 18 * (count - 1)) / count
        for i, label in enumerate(self.labels):
            x = i * (box_width + 18)
            c.setFillColor(colors.HexColor("#E8F0E7"))
            c.setStrokeColor(colors.HexColor("#527D69"))
            c.roundRect(x, 28, box_width, 52, 5, fill=1)
            c.setFillColor(colors.HexColor("#243B34"))
            c.setFont("Helvetica-Bold", 8)
            for line_index, line in enumerate(label.split("\n")):
                c.drawCentredString(
                    x + box_width / 2, 59 - line_index * 13, line
                )
            if i < count - 1:
                start = x + box_width + 3
                end = start + 11
                c.setStrokeColor(colors.HexColor("#527D69"))
                c.line(start, 54, end, 54)
                c.line(end - 4, 58, end, 54)
                c.line(end - 4, 50, end, 54)


class CoordinateDiagram(Flowable):
    """Draw the handed world axes and one source-cell-to-world example."""

    def __init__(self, width: float = 500, height: float = 180):
        super().__init__()
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        ox, oy = 95, 55
        c.setStrokeColor(colors.HexColor("#334A41"))
        c.setLineWidth(2)
        c.line(ox, oy, ox + 100, oy)
        c.line(ox, oy, ox, oy + 88)
        c.line(ox, oy, ox - 54, oy - 38)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(ox + 105, oy - 4, "X = east (column)")
        c.drawString(ox - 4, oy + 92, "Y = up")
        c.drawString(ox - 73, oy - 48, "Z = south (row)")
        c.setFillColor(colors.HexColor("#7DAE70"))
        c.rect(ox + 115, oy + 13, 135, 85, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(ox + 123, oy + 78, "source cell (c=4, r=6)")
        c.setFont("Helvetica", 9)
        c.drawString(ox + 123, oy + 59, "world center = (4.5, 0, 6.5)")
        c.drawString(ox + 123, oy + 40, "cell width = 1 world unit")
        c.drawString(ox + 123, oy + 21, "maze floor is the XZ plane")
        c.setFillColor(colors.HexColor("#243B34"))
        c.setFont("Helvetica", 8)
        c.drawString(ox - 30, 8, "one consistent right-handed convention")


class TriangleDiagram(Flowable):
    """Draw a perspective triangle and the nearer/farther depth comparison."""

    def __init__(self, width: float = 500, height: float = 160):
        super().__init__()
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        c.setStrokeColor(colors.HexColor("#395A4E"))
        c.line(40, 35, 40, 132)
        c.setFont("Helvetica", 8)
        c.drawString(10, 134, "camera")
        c.setFillColor(colors.HexColor("#90C48A"))
        p1 = [(140, 50), (255, 55), (198, 120)]
        path = c.beginPath()
        path.moveTo(*p1[0])
        path.lineTo(*p1[1])
        path.lineTo(*p1[2])
        path.close()
        c.drawPath(path, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#DA856D"))
        p2 = [(170, 67), (230, 69), (201, 102)]
        path = c.beginPath()
        path.moveTo(*p2[0])
        path.lineTo(*p2[1])
        path.lineTo(*p2[2])
        path.close()
        c.drawPath(path, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#243B34"))
        c.setFont("Helvetica", 9)
        c.drawString(285, 105, "far fragment: z = 6.0")
        c.drawString(285, 85, "near fragment: z = 3.2")
        c.drawString(285, 65, "keep only the smaller depth")
        c.drawString(285, 45, "then shade the visible pixel")
        c.setStrokeColor(colors.HexColor("#758B7D"))
        c.line(267, 89, 205, 87)


def build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=23, leading=27, textColor=colors.HexColor("#214535"),
            alignment=TA_CENTER, spaceAfter=12,
        ),
        "heading": ParagraphStyle(
            "HeadingCustom", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=15, leading=18, textColor=colors.HexColor("#214535"),
            spaceAfter=7,
        ),
        "subheading": ParagraphStyle(
            "SubheadingCustom", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=13, textColor=colors.HexColor("#426B56"),
            spaceBefore=5, spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "BodyCustom", parent=base["BodyText"], fontName="Helvetica",
            fontSize=8.6, leading=11.2, alignment=TA_LEFT, spaceAfter=5,
        ),
        "small": ParagraphStyle(
            "SmallCustom", parent=base["BodyText"], fontName="Helvetica",
            fontSize=7.6, leading=9.4, spaceAfter=3,
        ),
        "equation": ParagraphStyle(
            "EquationCustom", parent=base["BodyText"], fontName="Courier",
            fontSize=8.2, leading=11, leftIndent=14, spaceBefore=3, spaceAfter=5,
        ),
        "caption": ParagraphStyle(
            "CaptionCustom", parent=base["BodyText"], fontName="Helvetica-Oblique",
            fontSize=7.5, leading=9, alignment=TA_CENTER, spaceAfter=5,
        ),
    }


def image(path: Path, width: float, height: float) -> Image:
    img = Image(str(path))
    img._restrictSize(width, height)
    img.hAlign = "CENTER"
    return img


def footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D4DED5"))
    canvas.line(43, 36, letter[0] - 43, 36)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#66776C"))
    canvas.drawString(43, 23, "Computer Graphics Programming • GEIAL31L-B2a")
    canvas.drawRightString(letter[0] - 43, 23, f"Technical report • {document.page}")
    canvas.restoreState()


def build_report():
    styles = build_styles()
    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=letter,
        rightMargin=43,
        leftMargin=43,
        topMargin=42,
        bottomMargin=48,
        title="Worm's Garden Adventure 3D — Technical Report",
        author="Student project report (student name to be completed)",
        subject="Computer Graphics Programming GEIAL31L-B2a",
    )
    story = []
    p = lambda text, style="body": Paragraph(text, styles[style])
    story += [
        Spacer(1, 8),
        p("WORM'S GARDEN<br/>ADVENTURE 3D", "title"),
        p("Technical report • Computer Graphics Programming • GEIAL31L-B2a", "body"),
        p("<b>Student:</b> [write your name] &nbsp;&nbsp; <b>Date:</b> [complete before submission]", "body"),
        Spacer(1, 8),
        p("1. Goal and summary", "heading"),
        p(
            "This project converts the supplied 2D Worm's Garden maze into a playable 3D scene. "
            "It preserves the maze game rules, four collectible apples, nine water hazards, moving "
            "bird enemies, jumping, score, and level progression, while replacing the controllable "
            "worm with an articulated person. Each new level generates a different maze. The 3D part is a deliberately "
            "small software renderer: the source code exposes the geometry, coordinate transforms, "
            "projection, triangle clipping, lighting, texture sampling, and Z-buffer rather than "
            "delegating them to a game engine.",
        ),
        image(SCREENSHOTS / "gameplay.png", 500, 356),
        p("Figure 1. Fixed-seed gameplay overview with the live minimap and distance fog enabled.", "caption"),
        p(
            "The supplied Start2Dto3D.py is preserved under reference/. The new game is separate "
            "so that the 2D baseline remains readable and can be compared with the 3D conversion.",
        ),
        PageBreak(),
        p("2. World coordinates and data conversion", "heading"),
        p(
            "The game uses a right-handed world with X east, Y up, and Z south. The maze is stored "
            "as the original row/column grid: column c maps to X and row r maps to Z. A cell center "
            "is placed at (c + 0.5, 0, r + 0.5), with each cell equal to one world unit. The floor "
            "lies on the XZ plane. Wall height is 0.72 units, wall thickness 0.16, and the player's "
            "collision radius is 0.22.",
        ),
        CoordinateDiagram(),
        Spacer(1, 3),
        p(
            "The depth-first backtracker starts at (0, 7), visits an unvisited neighbor, and clears "
            "both sides of the shared wall. Its stack backtracks when a cell has no unvisited "
            "neighbors. The start's west wall and finish's east wall are then opened. This preserves "
            "a connected 23-by-15 maze while making geometry a view of the existing wall flags, not "
            "a second, independently generated layout.",
        ),
        PipelineDiagram(
            ["cell flags\nN/E/S/W", "world mesh\nX,Y,Z", "camera view\n4 x 4", "projection\nP or O", "pixels +\nZ-buffer"]
        ),
        p(
            "The input and rendering coordinate systems are kept distinct. Collision uses the "
            "world-space maze data; HUD text and the minimap are drawn after the 3D framebuffer.",
        ),
        PageBreak(),
        p("3. Geometry, transforms, and camera", "heading"),
        p(
            "Walls and markers are triangle meshes made from six quads. Each quad stores four "
            "vertices and is split into two triangles; UV coordinates are assigned to the face. "
            "Low-polygon UV spheres represent the person's head and face, apples, birds, and particles. Reusing the "
            "same mesh with different transforms avoids rebuilding the sphere geometry for every "
            "object.",
        ),
        p("A local vertex is moved to world space by a model matrix:", "body"),
        p("p_world = T * R_y(theta) * S * p_local", "equation"),
        p(
            "S scales the unit mesh into its object dimensions, R_y rotates it about the vertical "
            "axis, and T places it in the maze. A homogeneous point has a fourth coordinate of 1, "
            "so translation is part of the same matrix multiplication.",
        ),
        p("Camera coordinates and perspective projection", "subheading"),
        p(
            "look_at() builds orthonormal right, up, and forward camera axes and places them in the "
            "view matrix. In this implementation positive camera Z points forward. For camera-space "
            "point (x, y, z), vertical field of view phi, and viewport aspect a:",
        ),
        p("x_screen = W/2 * (1 + (x/z) * cot(phi/2) / a)", "equation"),
        p("y_screen = H/2 * (1 - (y/z) * cot(phi/2))", "equation"),
        p(
            "For example, with phi=65 degrees, a=4/3, and point (1, 0.5, 5), x_ndc is about "
            "0.240 and y_ndc is about 0.160. On an 800x600 viewport this is approximately "
            "(496, 252) pixels. Orthographic mode "
            "instead scales camera x and y by a fixed view height, so apparent size does not shrink "
            "with depth. P switches modes; Q/E and the wheel alter the view.",
        ),
        image(SCREENSHOTS / "orthographic.png", 460, 315),
        p("Figure 2. Orthographic projection; the maze remains a genuine 3D mesh scene.", "caption"),
        PageBreak(),
        p("4. Clipping, visibility, and rasterization", "heading"),
        p(
            "Triangles are transformed to camera space and clipped against a near plane at z=0.08 "
            "before projection. Each edge crossing is found by linear interpolation; the same "
            "fraction interpolates its UV coordinates. A clipped triangle can become a quadrilateral, "
            "which is triangulated as a fan. Back-facing triangles are discarded after their world "
            "normal is calculated.",
        ),
        TriangleDiagram(),
        p(
            "For each projected triangle, the rasterizer visits the integer pixel bounding box. "
            "Barycentric weights (a, b, c) indicate whether a pixel center is inside the triangle "
            "(each weight is non-negative and their sum is one). In perspective mode, depth and UVs "
            "use reciprocal-depth interpolation. A fragment replaces a pixel only when its depth "
            "is less than the value currently stored in the Z-buffer.",
        ),
        p("Perspective-correct UV and depth interpolation:", "subheading"),
        p("q = a/z0 + b/z1 + c/z2;  z_pixel = 1/q", "equation"),
        p("uv_pixel = (a*uv0/z0 + b*uv1/z1 + c*uv2/z2) / q", "equation"),
        p(
            "Orthographic mode uses linear depth and UV interpolation. The tests submit a near "
            "triangle followed by a farther one and check that the farther color cannot overwrite it. "
            "This demonstrates actual occlusion rather than painter's sorting.",
        ),
        PageBreak(),
        p("5. Lighting, textures, and game behavior", "heading"),
        p(
            "Per-triangle normals come from the cross product of two world-space edges. The lighting "
            "term is ambient plus diffuse: I = 0.34 + 0.66*max(0, n dot l), where n is the unit normal "
            "and l is a fixed normalized directional-light vector. Face color is multiplied by "
            "this intensity. Pillow builds repeatable 128x128 grass and staggered stone images; the "
            "rasterizer samples the material texture with the interpolated UV coordinate.",
        ),
        p("Gameplay adaptation", "subheading"),
        p(
            "Movement is time-based: the normalized WASD/arrow direction is multiplied by 4.6 world "
            "units/second and dt. X and Z movement are tested separately against each axis-aligned "
            "wall rectangle using the closest-point circle/rectangle test; this permits sliding "
            "along a wall without tunneling through it. The source maze has reciprocal wall flags, "
            "and birds select connected open neighbors and move between cell centers.",
        ),
        p(
            "The controllable character is an articulated person: low-polygon boxes form the "
            "torso, shirt, arms, legs, and shoes; spheres form the head, hands, and eyes. The "
            "limbs swing in opposition while walking and the face turns with the movement direction. "
            "Jump height is stored in world space as h(t)=0.95*sin(pi*t/0.48) for 0 <= t <= 0.48 s, with "
            "a 0.65 s cooldown. Water resets the person while h<0.5. Birds are placed at about "
            "0.77 units; contact is avoided when h>=0.68. These explicit thresholds replace the "
            "source game's screen-space jump and define height-aware collision behavior.",
        ),
        p(
            "Apples bob over their cell and disappear on collection. Birds flap, and collection or "
            "hazards spawn short-lived 3D particles. The default camera shows the entire maze from "
            "above. F switches to a closer overhead view centered on the person; switching back "
            "and pressing F again recenters the close view at the person's new location. The "
            "camera stays fixed between recenterings so its maze depth cache remains responsive. "
            "The renderer uses bilinear texture filtering and a stable 30 FPS cap to reduce "
            "texture shimmer and uneven motion. The HUD is drawn on top after the software "
            "framebuffer. Collecting all four apples and reaching the east exit starts a new maze, "
            "increases the bird count up to eight, and adds a level bonus.",
        ),
        image(SCREENSHOTS / "detail.png", 430, 300),
        p("Figure 3. Articulated person, birds, textured walls, and water from a focused overhead view.", "caption"),
        PageBreak(),
        p("6. Independent extensions", "heading"),
        p("Extension A — depth-based distance fog (graphics)", "subheading"),
        p(
            "After the depth test, each visible pixel blends toward the sky color by "
            "f=clamp((z-28)/55, 0, 0.58). This is a per-fragment image-processing effect: far "
            "surfaces lose contrast while nearby texture remains clearer. G enables/disables it. "
            "The paired captures use the same fixed maze seed and camera.",
        ),
        Table(
            [[
                image(SCREENSHOTS / "gameplay.png", 245, 175),
                image(SCREENSHOTS / "fog_off.png", 245, 175),
            ]],
            colWidths=[250, 250],
            style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]),
        ),
        p("Figure 4. Fog on (left) and off (right).", "caption"),
        p("Extension B — live minimap (gameplay/UI)", "subheading"),
        p(
            "The minimap is an independent top-down HUD view, not part of the 3D renderer. It plots "
            "the person, finish, remaining apples, water cells, and moving birds in maze-cell "
            "coordinates. M toggles it. It makes the large generated maze easier to navigate and "
            "provides a second way to verify that collected objects and moving enemies update.",
        ),
        Table(
            [[
                image(SCREENSHOTS / "gameplay.png", 245, 175),
                image(SCREENSHOTS / "minimap_off.png", 245, 175),
            ]],
            colWidths=[250, 250],
            style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]),
        ),
        p("Figure 5. Minimap enabled (left) and disabled (right).", "caption"),
        p(
            "These features are deliberately separate: fog changes color based on 3D depth, while "
            "the minimap adds a 2D navigation aid. Fog's visible limitation is that distant colors "
            "converge toward the sky tone; the minimap trades screen space for orientation.",
        ),
        PageBreak(),
        p("7. Tests, performance, and limitations", "heading"),
        p(
            "The automated suite contains thirteen focused tests: Y rotation, perspective/orthographic "
            "center projection, near-plane rejection and clipping, Z-buffer occlusion, maze "
            "connectivity and reciprocal walls, open start/finish, wall collision, collectible/"
            "hazard placement, and rendering at two framebuffer aspect ratios. The final run "
            "reported all tests passing. The original source and new game also both compile.",
        ),
        p("Measured performance (fixed seed 23; Python 3.13.15, NumPy 2.5.3)", "subheading"),
        Table(
            [
                ["Framebuffer", "Cold render + cache build", "Steady mean", "Steady median"],
                ["360 x 260", "385.41 ms", "30.60 ms", "30.62 ms"],
                ["480 x 345", "379.59 ms", "29.59 ms", "28.93 ms"],
            ],
            colWidths=[92, 152, 108, 108],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E4EEE5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#214535")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B7C7B8")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]),
        ),
        Spacer(1, 7),
        p(
            "The stationary-camera cache renders the maze once and reuses its color/depth buffers "
            "for moving objects. In this run the cold render took about 0.38 s; the 12-frame "
            "steady means were about 30 ms (roughly 33 frames/s), depending on framebuffer size "
            "and system load. Gameplay is capped at 30 FPS for steadier pacing. "
            "The two tested sizes had similar "
            "steady timing because per-triangle Python overhead is significant. Changing the view "
            "or projection invalidates the static cache and produces a noticeable one-frame pause; "
            "this is the main performance limitation of the pure-Python implementation.",
        ),
        p(
            "The window is resizable; each new framebuffer is projected with its own width/height "
            "aspect, then scaled to the current Pygame window. The tests cover 320x240 and 480x270 "
            "render targets. Further work could cache geometry by camera tiles, reduce the cold "
            "render cost, and add richer bird/flag meshes.",
        ),
        p(
            "<b>Source/assets and contribution note:</b> the supplied starter game is retained in "
            "reference/Start2Dto3D.py. The project creates its textures locally and uses no external "
            "models or rendering engine. This work was prepared with AI assistance; the student "
            "should review the code, add their name, record the live demonstration, and disclose "
            "tool assistance according to course policy.",
            "small",
        ),
    ]
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(OUTPUT)


if __name__ == "__main__":
    build_report()
