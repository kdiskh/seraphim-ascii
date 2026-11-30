import math
import pygame

pygame.init()
W, H = 1200, 900
screen = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()

FONT_SIZE = 10
font = pygame.font.SysFont("consolas", FONT_SIZE, bold=True)

CHARS = " .:-=+*#%@"

CELL_W = 7
CELL_H = 11
COLS = W // CELL_W
ROWS = H // CELL_H


def rotate_point(x, y, z, ax, ay, az):
    cos_x, sin_x = math.cos(ax), math.sin(ax)
    y, z = y * cos_x - z * sin_x, y * sin_x + z * cos_x

    cos_y, sin_y = math.cos(ay), math.sin(ay)
    x, z = x * cos_y + z * sin_y, -x * sin_y + z * cos_y

    cos_z, sin_z = math.cos(az), math.sin(az)
    x, y = x * cos_z - y * sin_z, x * sin_z + y * cos_z

    return x, y, z


def clamp_color(r, g, b):
    return (
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
    )


# Предрендер белых символов и кэш окрашенных копий
white_glyphs = {}
for ch in CHARS:
    if ch != " ":
        white_glyphs[ch] = font.render(ch, True, (255, 255, 255))

tinted_cache = {}
STEP_Q = 8


def get_tinted_glyph(char, color):
    qr = min(255, (color[0] // STEP_Q) * STEP_Q)
    qg = min(255, (color[1] // STEP_Q) * STEP_Q)
    qb = min(255, (color[2] // STEP_Q) * STEP_Q)
    key = (char, qr, qg, qb)
    surf = tinted_cache.get(key)
    if surf is None:
        base = white_glyphs.get(char)
        if base is None:
            return None
        surf = base.copy()
        surf.fill((qr, qg, qb), special_flags=pygame.BLEND_RGB_MULT)
        tinted_cache[key] = surf
    return surf


eye_points = []
eye_radius = 44.0
for lat in range(-90, 91, 6):
    lat_rad = math.radians(lat)
    cos_lat = math.cos(lat_rad)
    sin_lat = math.sin(lat_rad)
    for lon in range(-180, 181, 6):
        lon_rad = math.radians(lon)
        ex = eye_radius * cos_lat * math.cos(lon_rad)
        ey = eye_radius * sin_lat
        ez = eye_radius * cos_lat * math.sin(lon_rad)
        r_dist = math.hypot(ex, ey)
        angle_iris = math.atan2(ey, ex)
        vein = max(0.0, math.sin(lon_rad * 8.0 + lat_rad * 5.0)) ** 2 * 0.16
        eye_points.append((ex, ey, ez, lat, r_dist, angle_iris, vein))


# Переиспользуемые буферы z-буфера, символов и цветов (без лишних аллокаций каждый кадр)
INF_Z = 99999.0
z_buf = [[INF_Z] * COLS for _ in range(ROWS)]
ch_buf = [[" "] * COLS for _ in range(ROWS)]
col_buf = [[(0, 0, 0)] * COLS for _ in range(ROWS)]

num_chars_minus_1 = len(CHARS) - 1
inv_cell_w = 1.0 / CELL_W
inv_cell_h = 1.0 / CELL_H
half_w = W * 0.5
half_h = H * 0.5


def draw_3d_point(lx, ly, lz, color_base, intensity=1.0):
    denom = lz + 520.0
    if denom < 80.0:
        denom = 80.0
    scale = 830.0 / denom
    col = int((half_w + lx * scale) * inv_cell_w)
    row = int((half_h + ly * scale) * inv_cell_h)

    if 0 <= row < ROWS and 0 <= col < COLS:
        if lz < z_buf[row][col]:
            depth_norm = (lz + 210.0) / 420.0
            if depth_norm < 0.0:
                depth_norm = 0.0
            elif depth_norm > 1.0:
                depth_norm = 1.0

            brightness = (1.06 - depth_norm * 0.62) * intensity
            if brightness < 0.25:
                brightness = 0.25

            c_pos = brightness if brightness <= 1.0 else 1.0
            z_buf[row][col] = lz
            ch_buf[row][col] = CHARS[int(c_pos * num_chars_minus_1)]
            col_buf[row][col] = clamp_color(
                color_base[0] * brightness,
                color_base[1] * brightness,
                color_base[2] * brightness,
            )


wing_pairs = [
    (-138.0, -42.0, 0.92, -1.0),
    (-174.0, -6.0, 0.98, 1.0),
    (138.0, 42.0, 0.88, 1.0),
]

layers = [
    (15, 52.0, 88.0, 10.5, -18.0, (250, 248, 255), 1.15, 0.58),
    (17, 74.0, 128.0, 11.5, -9.0, (238, 236, 242), 1.05, 0.82),
    (19, 98.0, 166.0, 12.5, 0.0, (216, 214, 220), 0.94, 1.06),
    (17, 88.0, 148.0, 11.5, 10.0, (186, 184, 192), 0.82, 0.95),
    (15, 70.0, 122.0, 10.5, 20.0, (154, 152, 160), 0.70, 0.80),
]

start_ticks = pygame.time.get_ticks()
running = True

while running:
    # Без искусственного ограничения 120 FPS: позволяем идти настолько быстро, насколько тянет система
    clock.tick()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    elapsed_sec = (pygame.time.get_ticks() - start_ticks) * 0.001
    t = elapsed_sec * 4.5

    screen.fill((6, 6, 10))

    # Очищаем буферы на месте
    for r in range(ROWS):
        z_row = z_buf[r]
        c_row = ch_buf[r]
        for c in range(COLS):
            z_row[c] = INF_Z
            c_row[c] = " "

    # Плавное моргание центрального глаза
    blink_cycle = t % 12.0
    if blink_cycle < 1.1:
        openness = max(0.08, 0.5 * (1.0 + math.cos((blink_cycle / 1.1) * 2.0 * math.pi)))
    else:
        openness = 1.0

    hover_y = math.sin(t * 1.1) * 7.5
    wind_sway_z = math.sin(t * 0.95) * 0.04
    wind_rot_y = math.sin(t * 0.8) * 0.12

    # --- 1. ЦЕНТРАЛЬНЫЙ ГЛАЗ ---
    for ex, ey_base, ez, lat, r_dist, angle_iris, vein in eye_points:
        ey = ey_base * openness
        if ez <= 2.0:
            if r_dist < 9.5:
                if ex < -2.5 and ey < -2.5 and r_dist < 5.5:
                    col_eye = (225, 230, 240)
                    inten = 1.15
                else:
                    col_eye = (10, 10, 14)
                    inten = 1.0
            elif r_dist < 21.0:
                fibers = 0.84 + 0.16 * math.sin(angle_iris * 16.0 + r_dist * 0.3)
                col_eye = (88 * fibers, 114 * fibers, 128 * fibers)
                inten = 1.06
            elif r_dist < 25.5:
                col_eye = (202, 186, 182)
                inten = 0.96
            elif abs(lat) > 70 or r_dist > eye_radius * 0.87:
                col_eye = (198, 152, 152)
                inten = 0.95
            else:
                col_eye = (238 - vein * 60, 220 - vein * 75, 216 - vein * 65)
                inten = 1.02
        else:
            col_eye = (115, 108, 114)
            inten = 0.52

        wx, wy, wz = rotate_point(ex, ey, ez, 0.0, wind_rot_y, wind_sway_z)
        draw_3d_point(wx, wy + hover_y, wz, col_eye, inten)

    # --- 2. ШЕСТЬ ОБЪЁМНЫХ ПТИЧЬИХ КРЫЛЬЕВ ---
    for pair_idx, (ang_left_deg, ang_right_deg, w_scale, camber_dir) in enumerate(wing_pairs):
        flap_phase = t * 1.75 - pair_idx * 0.42
        stroke = math.sin(flap_phase)
        wrist_lag = math.sin(flap_phase - 0.55)

        for side in (-1.0, 1.0):
            base_deg = ang_left_deg if side < 0 else ang_right_deg
            base_rad = math.radians(base_deg)

            ax_x = math.cos(base_rad)
            ax_y = math.sin(base_rad)
            nx_x = -ax_y
            nx_y = ax_x

            for layer_idx, (
                num_feathers,
                min_len,
                max_len,
                feather_w,
                z_layer,
                col_base,
                l_inten,
                len_mult,
            ) in enumerate(layers):
                denom_f = float(max(1, num_feathers - 1))
                for f in range(num_feathers):
                    p = f / denom_f

                    arch_profile = math.sin(min(1.0, p * 1.12) * math.pi * 0.82)
                    tail_excess = max(0.0, p - 0.68) / 0.32
                    tip_taper = 1.0 - 0.28 * (tail_excess ** 1.35)
                    feather_len = (
                        min_len + (max_len - min_len) * arch_profile * tip_taper
                    ) * w_scale * len_mult

                    span_pos = 18.0 + p * 138.0 * w_scale
                    base_spread = (1.0 - p) * 22.0 * camber_dir * side
                    elbow_curve = math.sin(p * math.pi) * 22.0 * camber_dir * side + base_spread
                    flap_bend = stroke * (p ** 1.15) * 18.0

                    root_x = ax_x * span_pos + nx_x * (elbow_curve + flap_bend)
                    root_y = ax_y * span_pos + nx_y * (elbow_curve + flap_bend)

                    feather_wave = math.sin(flap_phase - p * 0.85 - layer_idx * 0.22)
                    sweep_angle = (
                        0.56 - p * 0.92
                    ) * side + (wrist_lag * 0.14 + feather_wave * 0.04) * side
                    f_ang = base_rad + sweep_angle
                    fdx = math.cos(f_ang)
                    fdy = math.sin(f_ang)
                    fnx = -fdy
                    fny = fdx

                    steps = 8
                    denom_s = float(max(1, steps - 1))
                    for s in range(steps):
                        u = s / denom_s

                        root_bulge = 1.0 + 0.25 / (1.0 + u * 6.0)
                        taper = (1.0 - u) ** 0.72 * math.sin(
                            min(1.0, u * 4.0 + 0.35) * math.pi * 0.5
                        )
                        cur_w = feather_w * taper * root_bulge

                        wave_u = math.sin(flap_phase - p * 0.9 - u * 0.85 - layer_idx * 0.22)
                        side_curve = (math.sin(u * math.pi * 0.7) * 7.0 + wave_u * 5.5 * u) * side
                        dome_z = math.sin(u * math.pi) * 8.5 * (1.0 - p * 0.35)
                        z_curve = dome_z + (u ** 1.15) * 12.0 + wave_u * (5.0 + u * 15.0)

                        cx = root_x + fdx * (u * feather_len) + fnx * side_curve
                        cy = root_y + fdy * (u * feather_len) + fny * side_curve
                        cz = z_layer + z_curve

                        sub_samples = max(1, int(cur_w * 0.45))
                        denom_k = float(max(1, sub_samples))
                        root_shade = 0.72 + 0.28 * min(1.0, u / 0.22)

                        for k in range(-sub_samples, sub_samples + 1):
                            frac_w = k / denom_k
                            px = cx + fnx * (frac_w * cur_w * 0.5)
                            py = cy + fny * (frac_w * cur_w * 0.5)

                            cyl_shade = 1.0 - 0.28 * (frac_w * frac_w)
                            p_inten = l_inten * root_shade * cyl_shade

                            wx, wy, wz = rotate_point(px, py, cz, 0.0, wind_rot_y, wind_sway_z)
                            draw_3d_point(wx, wy + hover_y, wz, col_base, p_inten)

    # --- 3. ПАКЕТНЫЙ ВЫВОД НА ЭКРАН ---
    blit_list = []
    for row in range(ROWS):
        c_row = ch_buf[row]
        col_row = col_buf[row]
        py = row * CELL_H
        for col in range(COLS):
            char = c_row[col]
            if char != " ":
                surf = get_tinted_glyph(char, col_row[col])
                if surf is not None:
                    blit_list.append((surf, (col * CELL_W, py)))

    if blit_list:
        screen.blits(blit_list, doreturn=False)

    pygame.display.set_caption(f"Seraphim Bird Wings | FPS: {clock.get_fps():.1f}")
    pygame.display.flip()

pygame.quit()
