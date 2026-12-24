"""Generate the locally rendered hero background video and poster.

Requirements: Python, NumPy, OpenCV, and imageio-ffmpeg.
The animation is deterministic and seamless at the loop boundary.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np


WIDTH = 1280
HEIGHT = 720
FPS = 24
DURATION = 12
FRAME_COUNT = FPS * DURATION
ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "ai_lceda" / "web" / "assets"
VIDEO_PATH = ASSET_DIR / "hero-ai-loop.mp4"
POSTER_PATH = ASSET_DIR / "hero-ai-poster.jpg"


def glow_layer(
    centers: list[tuple[float, float, float, tuple[float, float, float]]]
) -> np.ndarray:
    glow = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    for cx, cy, radius, color in centers:
        distance = ((xx - cx) ** 2 + (yy - cy) ** 2) / (radius * radius)
        falloff = np.exp(-distance * 2.2)[..., None]
        glow += falloff * np.asarray(color, dtype=np.float32)
    return glow


def project_point(
    x: float, y: float, z: float, angle: float, center_x: float, center_y: float
) -> tuple[int, int, float]:
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    rx = x * cos_a - z * sin_a
    rz = x * sin_a + z * cos_a
    ry = y * math.cos(angle * 0.31) - rz * math.sin(angle * 0.31)
    depth = y * math.sin(angle * 0.31) + rz * math.cos(angle * 0.31)
    perspective = 3.5 / (3.5 + depth)
    px = int(center_x + rx * 148 * perspective)
    py = int(center_y + ry * 148 * perspective)
    return px, py, perspective


def add_neon_drawing(
    frame: np.ndarray,
    drawing: np.ndarray,
    blur_radius: int,
    glow_gain: float,
    core_gain: float,
) -> None:
    glow = cv2.GaussianBlur(drawing, (0, 0), blur_radius)
    glow_float = glow.astype(np.float32)
    drawing_float = drawing.astype(np.float32)
    frame[:] = cv2.addWeighted(frame, 1.0, glow_float, glow_gain, 0)
    frame[:] = cv2.addWeighted(frame, 1.0, drawing_float, core_gain, 0)


def build_frame(index: int) -> np.ndarray:
    phase = 2 * math.pi * index / FRAME_COUNT

    # Dark hardware-lab base gradient.
    yy = np.linspace(0, 1, HEIGHT, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, WIDTH, dtype=np.float32)[None, :]
    frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    frame[..., 0] = 9 + yy * 8 + (1 - xx) * 3
    frame[..., 1] = 8 + yy * 7 + (1 - yy) * 2
    frame[..., 2] = 12 + yy * 9 + xx * 3

    glows = glow_layer(
        [
            (
                310 + math.sin(phase) * 80,
                350 + math.cos(phase * 2) * 50,
                330,
                (18, 70, 118),
            ),
            (
                930 + math.cos(phase) * 65,
                290 + math.sin(phase * 2) * 55,
                300,
                (92, 42, 124),
            ),
            (
                760 + math.sin(phase * 3) * 100,
                590 + math.cos(phase) * 35,
                210,
                (22, 95, 87),
            ),
        ]
    )
    frame += glows

    # Perspective circuit floor.
    floor = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    horizon = 470
    vanish = (WIDTH // 2, horizon)
    for offset in range(-900, 901, 150):
        cv2.line(
            floor,
            vanish,
            (WIDTH // 2 + offset, HEIGHT),
            (62, 37, 16),
            1,
            cv2.LINE_AA,
        )
    for row in range(8):
        y = horizon + int((HEIGHT - horizon) * (row / 8) ** 1.55)
        cv2.line(floor, (0, y), (WIDTH, y), (48, 29, 13), 1, cv2.LINE_AA)
    frame = cv2.addWeighted(frame, 1.0, floor.astype(np.float32), 0.48, 0)

    # Flowing luminous ribbons behind the hero title.
    ribbons = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for ribbon in range(6):
        points = []
        for step in range(81):
            x = -40 + step * (WIDTH + 80) / 80
            base_y = 175 + ribbon * 56
            wave = (
                math.sin(step * 0.115 + phase + ribbon * 0.7) * 34
                + math.sin(step * 0.047 - phase + ribbon * 1.2) * 25
            )
            points.append((int(x), int(base_y + wave)))
        color = (
            (245, 180, 62)
            if ribbon % 2 == 0
            else (245, 112, 170)
        )
        cv2.polylines(
            ribbons,
            [np.asarray(points, dtype=np.int32)],
            False,
            color,
            2 if ribbon in (0, 3) else 1,
            cv2.LINE_AA,
        )
    add_neon_drawing(frame, ribbons, blur_radius=15, glow_gain=0.38, core_gain=0.44)

    # Rotating neural/circuit core, with data pulses along connections.
    core = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    center_x, center_y = 930, 325
    knot_points: list[tuple[int, int, float]] = []
    point_count = 160
    for i in range(point_count):
        theta = 2 * math.pi * i / point_count
        radius = 1.18 + 0.31 * math.cos(5 * theta + phase * 2)
        x = radius * math.cos(3 * theta + phase)
        y = 0.68 * radius * math.sin(3 * theta + phase)
        z = 0.5 * math.sin(5 * theta + phase * 2)
        knot_points.append(project_point(x, y, z, phase * 0.65, center_x, center_y))

    for i in range(point_count):
        p1 = knot_points[i]
        p2 = knot_points[(i + 1) % point_count]
        depth = max(0.35, min(1.2, (p1[2] + p2[2]) * 0.5))
        color = (
            int(255 * depth),
            int(205 * depth),
            int(74 * depth),
        )
        cv2.line(core, (p1[0], p1[1]), (p2[0], p2[1]), color, 2, cv2.LINE_AA)
        if i % 9 == 0:
            p3 = knot_points[(i + 37) % point_count]
            cv2.line(
                core,
                (p1[0], p1[1]),
                (p3[0], p3[1]),
                (75, 52, 145),
                1,
                cv2.LINE_AA,
            )

    for pulse in range(7):
        position = ((index / FRAME_COUNT) * (pulse + 1) + pulse * 0.13) % 1
        point = knot_points[int(position * point_count) % point_count]
        cv2.circle(core, (point[0], point[1]), 5, (255, 245, 150), -1, cv2.LINE_AA)
        cv2.circle(core, (point[0], point[1]), 12, (115, 70, 35), 1, cv2.LINE_AA)

    # Chip package at the center of the core.
    chip_size = 72
    x0 = center_x - chip_size // 2
    y0 = center_y - chip_size // 2
    cv2.rectangle(
        core,
        (x0, y0),
        (x0 + chip_size, y0 + chip_size),
        (190, 116, 58),
        2,
        cv2.LINE_AA,
    )
    for pin in range(7):
        offset = 8 + pin * 9
        cv2.line(core, (x0 - 20, y0 + offset), (x0, y0 + offset), (105, 68, 35), 1)
        cv2.line(
            core,
            (x0 + chip_size, y0 + offset),
            (x0 + chip_size + 20, y0 + offset),
            (105, 68, 35),
            1,
        )
        cv2.line(core, (x0 + offset, y0 - 20), (x0 + offset, y0), (105, 68, 35), 1)
        cv2.line(
            core,
            (x0 + offset, y0 + chip_size),
            (x0 + offset, y0 + chip_size + 20),
            (105, 68, 35),
            1,
        )
    add_neon_drawing(frame, core, blur_radius=12, glow_gain=0.64, core_gain=0.68)

    # Floating particles give the loop a cinematic depth.
    particles = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for particle in range(36):
        seed = particle * 1.618
        x = int(
            (seed * 173 + math.sin(phase + particle) * 48)
            % WIDTH
        )
        y = int(
            (seed * 97 + math.cos(phase * 2 + particle * 0.3) * 36)
            % HEIGHT
        )
        color = (230, 180, 70) if particle % 3 else (220, 108, 170)
        cv2.circle(particles, (x, y), 1 + particle % 2, color, -1, cv2.LINE_AA)
    add_neon_drawing(frame, particles, blur_radius=5, glow_gain=0.25, core_gain=0.38)

    # Keep the left and edges dark enough for white landing-page typography.
    x_norm = np.linspace(0, 1, WIDTH, dtype=np.float32)[None, :]
    y_norm = np.linspace(0, 1, HEIGHT, dtype=np.float32)[:, None]
    vignette = (
        0.54
        + 0.18 * np.clip((x_norm - 0.16) / 0.72, 0, 1)
        + 0.08 * np.sin(y_norm * math.pi)
    )
    frame *= vignette[..., None]
    frame = np.clip(frame, 0, 255).astype(np.uint8)
    # Invert the composition into a light, pastel loop for the light theme.
    return 255 - frame


def generate() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-vf",
        "eq=saturation=0.72:contrast=0.82:brightness=0.04",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "25",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(VIDEO_PATH),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for index in range(FRAME_COUNT):
            frame = build_frame(index)
            if index == 0:
                success, encoded = cv2.imencode(
                    ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90]
                )
                if not success:
                    raise RuntimeError("failed to encode hero poster")
                POSTER_PATH.write_bytes(encoded.tobytes())
            process.stdin.write(frame.tobytes())
    finally:
        process.stdin.close()
        return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {return_code}")
    print(f"Generated {VIDEO_PATH} ({VIDEO_PATH.stat().st_size} bytes)")
    print(f"Generated {POSTER_PATH} ({POSTER_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    generate()
