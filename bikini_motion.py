#!/usr/bin/env python3
"""'낼 모레 47세 아주미의 흔한 비키니샷' 세로형 모션그래픽 MP4 생성기.

배경 이미지(bikini_bg.jpg) 위에 글자 애니메이션을 얹어 ffmpeg(libx264)로 인코딩합니다.

    python3 bikini_motion.py [출력경로.mp4]

필요: Python 3, Pillow, numpy, ffmpeg, fonts/ 폴더의 Black Han Sans·Jua (OFL)
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
BG_PATH = os.path.join(HERE, "bikini_bg.jpg")
FONT_BIG = os.path.join(HERE, "fonts", "BlackHanSans-Regular.ttf")
FONT_CUTE = os.path.join(HERE, "fonts", "Jua-Regular.ttf")

FPS = 30
DURATION = 8.5
FRAMES = int(FPS * DURATION)

PINK = (255, 92, 168)
HOTPINK = (255, 46, 136)
YELLOW = (255, 228, 92)
ORANGE = (255, 140, 60)
WHITE = (255, 255, 255)
PLUM = (92, 20, 70)


# ---------- easing ----------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, start, dur):
    return clamp((t - start) / dur)


def ease_out_cubic(p):
    return 1 - (1 - clamp(p)) ** 3


def ease_out_back(p, s=2.2):
    p = clamp(p) - 1
    return p * p * ((s + 1) * p + s) + 1


def ease_out_bounce(p):
    p = clamp(p)
    n, d = 7.5625, 2.75
    if p < 1 / d:
        return n * p * p
    if p < 2 / d:
        p -= 1.5 / d
        return n * p * p + 0.75
    if p < 2.5 / d:
        p -= 2.25 / d
        return n * p * p + 0.9375
    p -= 2.625 / d
    return n * p * p + 0.984375


# ---------- glyph sprites ----------
def gradient(w, h, top, bottom):
    a = np.linspace(0, 1, h)[:, None, None]
    g = np.array(top)[None, None, :] * (1 - a) + np.array(bottom)[None, None, :] * a
    g = np.repeat(g, w, axis=1).astype(np.uint8)
    return Image.fromarray(g, "RGB")


def make_sprite(text, font, top, bottom, stroke=PLUM, stroke_w=10, outer=WHITE, outer_w=6):
    """그라데이션 채움 + 두 겹 외곽선 + 그림자를 가진 RGBA 스프라이트."""
    pad = stroke_w + outer_w + 30
    l, t, r, b = font.getbbox(text, stroke_width=stroke_w + outer_w)
    w, h = r - l + pad * 2, b - t + pad * 2
    origin = (pad - l, pad - t)

    def mask(sw):
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).text(origin, text, font=font, fill=255, stroke_width=sw, stroke_fill=255)
        return m

    m_outer = mask(stroke_w + outer_w)
    m_stroke = mask(stroke_w)
    m_fill = mask(0)

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (40, 0, 30, 0))
    shadow.putalpha(m_outer.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.55)))
    out.alpha_composite(shadow, (8, 12))
    out.paste(Image.new("RGBA", (w, h), outer + (255,)), (0, 0), m_outer)
    out.paste(Image.new("RGBA", (w, h), stroke + (255,)), (0, 0), m_stroke)
    fill = gradient(w, h, top, bottom).convert("RGBA")
    out.paste(fill, (0, 0), m_fill)
    # 윗부분 광택 하이라이트
    gloss = Image.new("L", (w, h), 0)
    ImageDraw.Draw(gloss).rectangle([0, 0, w, int(h * 0.42)], fill=70)
    gloss = Image.composite(gloss, Image.new("L", (w, h), 0), m_fill)
    out.paste(Image.new("RGBA", (w, h), (255, 255, 255, 255)), (0, 0), gloss)
    return out


def make_warning_sticker(f_head, f_body):
    """노란 경고 스티커: 줄무늬 테이프 + ⚠ 삼각형 + '주의: 실물과는 다름ㅋ'."""
    head, body, kk = "주의:", " 실물과는 다름", "ㅋ"
    tri = 96
    w_text = f_head.getlength(head) + f_body.getlength(body) + f_body.getlength(kk)
    pw, ph = int(tri + 28 + w_text + 90), 200
    pad = 30
    img = Image.new("RGBA", (pw + pad * 2, ph + pad * 2), (0, 0, 0, 0))
    # 그림자
    sh = Image.new("L", img.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad, pad + pw, pad + ph], 26, fill=150)
    img.alpha_composite(Image.merge("RGBA", (*[Image.new("L", img.size, 20)] * 3, sh.filter(ImageFilter.GaussianBlur(10)))), (8, 12))
    # 본체
    card = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, pw - 1, ph - 1], 26, fill=(255, 214, 40, 255), outline=(25, 20, 20, 255), width=8)
    # 위·아래 경고 테이프 줄무늬
    stripes = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for x in range(-ph, pw + ph, 44):
        sd.polygon([(x, 0), (x + 22, 0), (x + 22 - 26, 26), (x - 26, 26)], fill=(25, 20, 20, 255))
        sd.polygon([(x, ph - 26), (x + 22, ph - 26), (x + 22 - 26, ph), (x - 26, ph)], fill=(25, 20, 20, 255))
    m = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, pw - 1, ph - 1], 26, fill=255)
    card.alpha_composite(Image.composite(stripes, Image.new("RGBA", (pw, ph)), m))
    d.rounded_rectangle([0, 0, pw - 1, ph - 1], 26, outline=(25, 20, 20, 255), width=8)
    # ⚠ 삼각형
    tx, cy = 46, ph / 2
    d.polygon([(tx + tri / 2, cy - tri * 0.48), (tx + tri, cy + tri * 0.42), (tx, cy + tri * 0.42)],
              fill=(230, 30, 40, 255), outline=(25, 20, 20, 255), width=6)
    d.rectangle([tx + tri / 2 - 6, cy - tri * 0.18, tx + tri / 2 + 6, cy + tri * 0.18], fill=WHITE + (255,))
    d.ellipse([tx + tri / 2 - 7, cy + tri * 0.24, tx + tri / 2 + 7, cy + tri * 0.36], fill=WHITE + (255,))
    # 글자
    x = tx + tri + 28
    for txt, font, col in [(head, f_head, (215, 20, 35)), (body, f_body, (25, 20, 20)), (kk, f_body, HOTPINK)]:
        bb = font.getbbox(txt)
        d.text((x, cy - (bb[1] + bb[3]) / 2), txt, font=font, fill=col + (255,))
        x += font.getlength(txt)
    img.alpha_composite(card, (pad, pad))
    return img


def place(frame, sprite, cx, cy, scale=1.0, angle=0.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    s = sprite
    if abs(scale - 1) > 1e-3:
        s = s.resize((max(1, int(s.width * scale)), max(1, int(s.height * scale))), Image.BICUBIC)
    if abs(angle) > 0.05:
        s = s.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = s.getchannel("A").point(lambda v: int(v * alpha))
        s = s.copy()
        s.putalpha(a)
    frame.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))


def star(draw, cx, cy, r, color):
    k = r * 0.22
    pts = [(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
           (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)]
    draw.polygon(pts, fill=color)


def heart(draw, cx, cy, r, color):
    draw.ellipse([cx - r, cy - r * 0.75, cx, cy + r * 0.25], fill=color)
    draw.ellipse([cx, cy - r * 0.75, cx + r, cy + r * 0.25], fill=color)
    draw.polygon([(cx - r * 0.97, cy - 0.1 * r), (cx + r * 0.97, cy - 0.1 * r), (cx, cy + r * 1.05)], fill=color)


# ---------- layout ----------
def char_layout(chars, font, cx, gap=0):
    adv = [font.getlength(c) + gap for c in chars]
    total = sum(adv) - gap
    x = cx - total / 2
    out = []
    for c, a in zip(chars, adv):
        out.append(x + (a - gap) / 2)
        x += a
    return out


def main(out_path):
    bg = Image.open(BG_PATH).convert("RGB")
    W, H = bg.size
    W -= W % 2
    H -= H % 2
    bg = bg.crop((0, 0, W, H))
    cx = W / 2

    f_small = ImageFont.truetype(FONT_CUTE, 118)
    f_num = ImageFont.truetype(FONT_BIG, 250)
    f_mid = ImageFont.truetype(FONT_CUTE, 150)
    f_big = ImageFont.truetype(FONT_BIG, 172)

    # 1줄: "낼 모레" + "47세"
    s_nael = make_sprite("낼 모레", f_small, WHITE, (255, 214, 236), stroke=HOTPINK, stroke_w=8)
    num_cache = {}

    def num_sprite(n):
        if n not in num_cache:
            num_cache[n] = make_sprite(str(n), f_num, YELLOW, ORANGE, stroke=PLUM, stroke_w=12)
        return num_cache[n]

    s_se = make_sprite("세", f_num, YELLOW, ORANGE, stroke=PLUM, stroke_w=12)
    w_nael = f_small.getlength("낼 모레")
    w_num = f_num.getlength("47")
    w_se = f_num.getlength("세")
    gap1 = 34
    row1_w = w_nael + gap1 + w_num + w_se
    x0 = cx - row1_w / 2
    nael_cx = x0 + w_nael / 2
    num_cx = x0 + w_nael + gap1 + w_num / 2
    se_cx = x0 + w_nael + gap1 + w_num + w_se / 2
    y_row1 = 250
    nael_cy = y_row1 + 40

    # 2줄: "아주미의"
    t2 = "아주미의"
    s2 = [make_sprite(c, f_mid, WHITE, (255, 222, 240), stroke=HOTPINK, stroke_w=9) for c in t2]
    x2 = char_layout(t2, f_mid, cx, gap=6)
    y_row2 = 480

    # 3줄: "흔한 비키니샷"
    t3 = "흔한 비키니샷"
    s3 = [None if c == " " else make_sprite(c, f_big, (255, 150, 205), HOTPINK, stroke=PLUM, stroke_w=11)
          for c in t3]
    x3 = char_layout(t3, f_big, cx, gap=4)
    y_row3 = 690

    # 경고 스티커
    s_warn = make_warning_sticker(ImageFont.truetype(FONT_BIG, 92), ImageFont.truetype(FONT_CUTE, 84))
    warn_cx, warn_cy = cx, H - 330
    T_WARN = 4.9

    rng = random.Random(47)
    sparkles = [(rng.uniform(60, W - 60), rng.uniform(120, 860), rng.uniform(14, 30), rng.uniform(0, 6.28),
                 rng.uniform(2.5, 5.0)) for _ in range(26)]
    burst = [(rng.uniform(0, 6.28), rng.uniform(260, 620), rng.uniform(12, 26)) for _ in range(22)]
    hearts = [(rng.uniform(80, W - 80), rng.uniform(0, 3.0), rng.uniform(22, 40), rng.uniform(-1, 1))
              for _ in range(14)]

    T_STAMP = 1.55
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for i in range(FRAMES):
        t = i / FPS

        # 배경: 천천히 줌인(켄 번즈)
        z = 1.0 + 0.06 * (t / DURATION)
        zw, zh = W / z, H / z
        left, top = (W - zw) / 2, (H - zh) * 0.25
        frame = bg.resize((W, H), Image.BICUBIC, box=(left, top, left + zw, top + zh))
        bright = 0.55 + 0.45 * ease_out_cubic(prog(t, 0, 0.5))
        if bright < 1:
            frame = Image.eval(frame, lambda v, b=bright: int(v * b))
        frame = frame.convert("RGBA")

        # 상단 가독성용 그라데이션
        if t > 0.2:
            a = ease_out_cubic(prog(t, 0.2, 0.6))
            shade = np.zeros((960, W, 4), np.uint8)
            shade[..., 0:3] = (60, 10, 50)
            shade[..., 3] = (np.linspace(150, 0, 960)[:, None] * a).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(shade, "RGBA"), (0, 0))

        # 도장 찍힐 때 화면 흔들림
        shake = 0.0
        if T_STAMP <= t < T_STAMP + 0.3:
            shake = 18 * (1 - prog(t, T_STAMP, 0.3)) * math.sin(t * 90)
        if T_WARN <= t < T_WARN + 0.3:
            shake = 14 * (1 - prog(t, T_WARN, 0.3)) * math.sin(t * 90)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        idle = max(0.0, t - 4.0)

        # --- "낼 모레": 왼쪽에서 슬라이드 ---
        p = ease_out_back(prog(t, 0.25, 0.55), 1.6)
        if t >= 0.25:
            place(layer, s_nael, nael_cx - (1 - p) * 700, nael_cy + math.sin(idle * 3) * 6,
                  angle=-6 + (1 - p) * 20, alpha=clamp(prog(t, 0.25, 0.2)))

        # --- 숫자: 20→47 슬롯머신 카운트 후 도장 ---
        if t >= 0.7:
            if t < T_STAMP:
                n = 20 + int(27 * ease_out_cubic(prog(t, 0.7, T_STAMP - 0.75)))
                jit = math.sin(t * 60) * 8
                place(layer, num_sprite(min(n, 46)), num_cx, y_row1 + jit, scale=0.85, alpha=0.9)
            else:
                ps = prog(t, T_STAMP, 0.35)
                sc = 1.9 - 0.9 * ease_out_back(ps, 3.0)
                pulse = 1 + 0.035 * math.sin(idle * 4)
                place(layer, num_sprite(47), num_cx, y_row1, scale=sc * pulse, angle=4 * math.sin(idle * 2.2),
                      alpha=clamp(ps * 3))
        # "세"
        if t >= 0.9:
            p = ease_out_back(prog(t, 0.9, 0.45))
            place(layer, s_se, se_cx, y_row1 + math.sin(idle * 3 + 1) * 6, scale=p, angle=(1 - p) * -40)

        # --- "아주미의": 글자별 팝 ---
        for k, (sp, x) in enumerate(zip(s2, x2)):
            st = 1.95 + k * 0.09
            if t >= st:
                p = ease_out_back(prog(t, st, 0.42))
                wob = math.sin(idle * 3.4 + k * 0.9) * 8
                place(layer, sp, x, y_row2 + wob, scale=p, angle=(1 - p) * 30 * (-1) ** k + math.sin(idle * 2 + k) * 2)

        # --- "흔한 비키니샷": 위에서 떨어지며 바운스 ---
        for k, (sp, x) in enumerate(zip(s3, x3)):
            if sp is None:
                continue
            st = 2.55 + k * 0.08
            if t >= st:
                p = ease_out_bounce(prog(t, st, 0.6))
                y = y_row3 - (1 - p) * 520
                wob = math.sin(idle * 3.4 + k * 0.8 + 2) * 9
                sq = 1 + 0.08 * math.sin(idle * 6 + k)
                place(layer, sp, x, y + wob, scale=sq if idle > 0 else 1.0,
                      angle=math.sin(idle * 2.5 + k) * 3)

        # 하트 밑줄 (비키니샷 아래 물결)
        if t >= 3.5:
            pw = ease_out_cubic(prog(t, 3.5, 0.45))
            d = ImageDraw.Draw(layer)
            xa = x3[3] - 70
            xb = xa + (x3[-1] + 80 - xa) * pw
            pts = [(x, y_row3 + 118 + 10 * math.sin((x - xa) / 28 - t * 8)) for x in np.arange(xa, xb, 6)]
            if len(pts) > 1:
                d.line(pts, fill=WHITE + (255,), width=20, joint="curve")
                d.line(pts, fill=YELLOW + (255,), width=10, joint="curve")

        # 도장 순간 별 폭발
        d = ImageDraw.Draw(layer)
        if T_STAMP <= t < T_STAMP + 0.8:
            pb = prog(t, T_STAMP, 0.8)
            for ang, dist, r in burst:
                rr = ease_out_cubic(pb) * dist
                star(d, num_cx + math.cos(ang) * rr, y_row1 + math.sin(ang) * rr * 0.7, r * (1 - pb) + 2,
                     YELLOW + (int(255 * (1 - pb)),))

        # 반짝이
        if t > 1.0:
            for sx, sy, r, ph, sp in sparkles:
                tw = max(0.0, math.sin(t * sp + ph))
                if tw > 0.1:
                    star(d, sx, sy, r * tw, WHITE + (int(230 * tw),))

        # 떠오르는 하트
        if t > 4.0:
            for hx, delay, r, drift in hearts:
                ht = t - 4.0 - delay
                if ht < 0:
                    continue
                hy = H * 0.62 - ht * 260
                if hy < 120:
                    continue
                a = clamp(ht * 3) * clamp((hy - 120) / 300)
                heart(d, hx + math.sin(ht * 3) * 30 * drift, hy, r, PINK + (int(220 * a),))

        # "주의: 실물과는 다름ㅋ" 스티커가 철썩 붙음
        if t >= T_WARN:
            pw_ = prog(t, T_WARN, 0.32)
            sc = 2.6 - 1.6 * ease_out_back(pw_, 2.4)
            wt = t - T_WARN - 0.4
            wig = 0.0 if wt < 0 else math.sin(wt * 9) * 3 * math.exp(-wt * 1.2) + math.sin(wt * 2.4) * 1.2
            place(layer, s_warn, warn_cx, warn_cy, scale=sc * (1 + 0.02 * math.sin(max(0, wt) * 5)),
                  angle=-5 + wig, alpha=clamp(pw_ * 4))

        frame.alpha_composite(layer, (int(shake), int(shake * 0.4)))

        # 시작 플래시 / 끝 페이드
        flash_t = T_STAMP if t < T_WARN else T_WARN
        if flash_t <= t < flash_t + 0.15:
            fl = 1 - prog(t, flash_t, 0.15)
            frame = Image.blend(frame, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.45 * fl)

        proc.stdin.write(frame.convert("RGB").tobytes())
        if i == int(6.5 * FPS) and os.environ.get("PREVIEW"):
            frame.convert("RGB").save(os.environ["PREVIEW"])

    proc.stdin.close()
    proc.wait()
    print("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "bikini_motion.mp4"))
