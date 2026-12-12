#!/usr/bin/env python3
"""세호 생일축하 릴스 (1080x1920, 9.5초, 모션그래픽 + 합성 음악).
Pillow로 프레임 렌더 -> numpy로 음악 합성 -> ffmpeg로 합치기.
    python3 make_birthday_reels.py [출력.mp4]
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 9.5
N = int(FPS * DUR)
OUT = sys.argv[1] if len(sys.argv) > 1 else "birthday_seho_reels.mp4"
KO = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BEAT = 0.36  # 초/박 (약 167bpm)

# ---------------- 음악 ----------------
SR = 44100
def hz(n): return 440 * 2 ** ((n - 69) / 12)
G4, A4, B4, C5, D5, E5, F5, G5 = 67, 69, 71, 72, 74, 76, 77, 79
mel = [  # (음, 시작박, 길이박)
 (G4,0,.75),(G4,.75,.25),(A4,1,1),(G4,2,1),(C5,3,1),(B4,4,2),
 (G4,6,.75),(G4,6.75,.25),(A4,7,1),(G4,8,1),(D5,9,1),(C5,10,2),
 (G4,12,.75),(G4,12.75,.25),(G5,13,1),(E5,14,1),(C5,15,1),(B4,16,1),(A4,17,1),
 (F5,18,.75),(F5,18.75,.25),(E5,19,1),(C5,20,1),(D5,21,1),(C5,22,2.5)]
chords = [(48,52,55)]*3+[(43,47,50)]*0  # 사용 안 함(아래서 직접 지정)
bars = [(48,52,55),(48,52,55),(55,59,62),(48,52,55),
        (48,52,55),(48,52,55),(55,59,62),(48,52,55),
        (48,52,55),(48,52,55),(48,52,55),(55,59,62),
        (53,57,60),(48,52,55),(55,59,62),(48,52,55)]  # 3/4 마디(8마디 x2)
def bars_for(i):
    return [(48,52,55),(55,59,62),(48,52,55),(55,59,62),(48,52,55),(48,52,55),(53,57,60),(48,52,55)][i % 8] if False else None

def synth():
    t_total = int(SR * DUR)
    y = np.zeros(t_total)
    def add(freq, start, length, amp, kind):
        s = int(start * SR); n = int(length * SR)
        if s >= t_total: return
        n = min(n, t_total - s)
        t = np.arange(n) / SR
        if kind == "bell":
            w = (np.sin(2*np.pi*freq*t) + .45*np.sin(2*np.pi*2*freq*t) + .2*np.sin(2*np.pi*3*freq*t)
                 + .12*np.sin(2*np.pi*4.01*freq*t))
            env = np.minimum(1, t/0.005) * np.exp(-t*3.2)
        elif kind == "pad":
            w = np.sin(2*np.pi*freq*t) + .3*np.sin(2*np.pi*2*freq*t)
            env = np.minimum(1, t/0.01) * np.exp(-t*7)
        else:  # bass
            w = np.sin(2*np.pi*freq*t) + .25*np.sin(2*np.pi*2*freq*t)
            env = np.minimum(1, t/0.005) * np.exp(-t*5)
        y[s:s+n] += amp * w * env
    for m, b, l in mel:
        add(hz(m), b*BEAT, max(l*BEAT*1.6, .5), .20, "bell")
    # 3/4 반주: 박1 베이스, 박2·3 코드
    prog = [(36,(60,64,67)),(43,(62,67,71)),(36,(60,64,67)),(43,(62,67,71)),
            (36,(60,64,67)),(36,(60,64,67)),(41,(60,65,69)),(36,(60,64,67))]
    for bar in range(8):
        root, ch = prog[bar]
        b0 = bar * 3
        add(hz(root), b0*BEAT, .3, .30, "bass")
        for k in (1, 2):
            for c in ch:
                add(hz(c-12), (b0+k)*BEAT, .18, .06, "pad")
    # 피날레 코드 + 반짝임
    fin = 24 * BEAT
    for c in (60, 64, 67, 72, 76):
        add(hz(c), fin, 1.0, .08, "bell")
    add(hz(36), fin, .8, .3, "bass")
    # 반짝 효과음 (인트로)
    for i in range(6):
        add(hz(96 + (i % 3) * 4), .02 + i*.04, .4, .03, "bell")
    # 시작 'whoosh' + 짧은 리버브
    d = int(.09 * SR)
    rev = y.copy()
    for k, g in ((1, .35), (2, .22), (3, .12)):
        rev[d*k:] += g * y[:-d*k]
    y = rev
    fade = int(.4*SR)
    y[-fade:] *= np.linspace(1, 0, fade)
    y /= max(1e-9, np.abs(y).max()) / .85
    return (y * 32767).astype(np.int16)

def write_wav(path):
    pcm = synth()
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

# ---------------- 비주얼 ----------------
def ease_out_back(x, s=1.9):
    x = min(max(x, 0), 1); x -= 1
    return 1 + (s+1)*x**3 + s*x**2
def ease_out(x): x = min(max(x, 0), 1); return 1 - (1-x)**3
def clamp(x, a=0, b=1): return max(a, min(b, x))

def font(path, size): return ImageFont.truetype(path, size)
_cache = {}
def text_img(txt, path, size, fill, stroke=0, shadow=True):
    key = (txt, path, size, fill, stroke)
    if key in _cache: return _cache[key]
    f = font(path, size)
    pad = 60
    bb = f.getbbox(txt, stroke_width=stroke)
    w, h = bb[2]-bb[0]+pad*2, bb[3]-bb[1]+pad*2
    im = Image.new("RGBA", (w, h), (0,0,0,0))
    d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new("RGBA", (w, h), (0,0,0,0))
        ImageDraw.Draw(sh).text((pad-bb[0], pad-bb[1]+10), txt, font=f, fill=(80,20,90,150), stroke_width=stroke, stroke_fill=(80,20,90,150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    d.text((pad-bb[0], pad-bb[1]), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)
    _cache[key] = im
    return im

def put(base, im, cx, cy, scale=1.0, alpha=1.0, rot=0):
    if scale <= 0.01 or alpha <= 0.01: return
    if abs(scale-1) > .002:
        im = im.resize((max(1,int(im.width*scale)), max(1,int(im.height*scale))), Image.BILINEAR)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = im.getchannel("A").point(lambda v: int(v*alpha)); im = im.copy(); im.putalpha(a)
    base.alpha_composite(im, (int(cx - im.width/2), int(cy - im.height/2)))

# 배경: 부드러운 그라데이션 2종을 시간에 따라 섞기
yy = np.linspace(0, 1, H)[:, None, None]
def grad(c1, c2): return (np.array(c1)[None,None,:]*(1-yy) + np.array(c2)[None,None,:]*yy) * np.ones((1, W, 1))
BG1 = grad((255,126,95), (120,60,200)); BG2 = grad((255,94,160), (60,90,230))

random.seed(7)
conf = [dict(x=random.uniform(0,W), y0=random.uniform(-H,0), v=random.uniform(220,520),
             s=random.uniform(14,30), ph=random.uniform(0,6.28), w=random.uniform(1.5,4),
             col=random.choice([(255,230,90),(255,255,255),(110,230,255),(255,120,170),(160,255,170)]),
             t0=random.uniform(0,DUR-1)) for _ in range(110)]
balloons = [dict(x=random.uniform(80,W-80), v=random.uniform(150,260), t0=random.uniform(0,3.5),
                 r=random.uniform(55,85), col=c, ph=random.uniform(0,6)) 
            for c in [(255,90,120),(255,210,70),(90,200,255),(170,120,255),(110,230,160),(255,150,80),(255,110,200)]]
bokeh = [dict(x=random.uniform(0,W), y=random.uniform(0,H), r=random.uniform(30,120), s=random.uniform(.2,.6), ph=random.uniform(0,6)) for _ in range(14)]

def draw_balloon(d, cx, cy, r, col):
    d.line([(cx, cy+r*1.2), (cx+8, cy+r*2.4), (cx-6, cy+r*3.2)], fill=(255,255,255,170), width=3)
    d.polygon([(cx, cy+r*1.1), (cx-12, cy+r*1.4), (cx+12, cy+r*1.4)], fill=col+(255,))
    d.ellipse([cx-r*.85, cy-r, cx+r*.85, cy+r*1.2], fill=col+(255,))
    d.ellipse([cx-r*.5, cy-r*.7, cx-r*.2, cy-r*.35], fill=(255,255,255,120))

def draw_cake(d, cx, cy, s, t):
    # 접시
    d.rounded_rectangle([cx-300*s, cy+110*s, cx+300*s, cy+140*s], 14, fill=(255,255,255,255))
    # 아래 단
    d.rounded_rectangle([cx-250*s, cy+10*s, cx+250*s, cy+115*s], 22, fill=(255,170,200,255))
    d.rounded_rectangle([cx-250*s, cy+10*s, cx+250*s, cy+45*s], 22, fill=(255,255,255,255))
    # 윗 단
    d.rounded_rectangle([cx-170*s, cy-90*s, cx+170*s, cy+15*s], 20, fill=(255,215,120,255))
    d.rounded_rectangle([cx-170*s, cy-90*s, cx+170*s, cy-55*s], 20, fill=(255,255,255,255))
    for i, x in enumerate(range(-140, 150, 70)):
        d.ellipse([cx+(x-10)*s, cy-62*s, cx+(x+10)*s, cy-30*s], fill=(255,255,255,255))
    # 장식
    for x in range(-200, 210, 80):
        d.ellipse([cx+(x-12)*s, cy+60*s, cx+(x+12)*s, cy+84*s], fill=(255,90,130,255))
    # 초
    for i, x in enumerate((-90, 0, 90)):
        d.rectangle([cx+(x-9)*s, cy-170*s, cx+(x+9)*s, cy-88*s], fill=(110,200,255,255) if i%2==0 else (255,120,170,255))
        fl = 1 + .15*math.sin(t*18 + i*2)
        fx, fy = cx+x*s, cy-195*s
        d.ellipse([fx-20*s*fl, fy-34*s*fl, fx+20*s*fl, fy+24*s*fl], fill=(255,180,40,255))
        d.ellipse([fx-10*s*fl, fy-16*s*fl, fx+10*s*fl, fy+16*s*fl], fill=(255,245,170,255))

def star(d, cx, cy, r, col):
    pts = []
    for i in range(8):
        a = math.pi/4*i; rr = r if i % 2 == 0 else r*.22
        pts.append((cx+rr*math.cos(a), cy+rr*math.sin(a)))
    d.polygon(pts, fill=col)

def heart(d, cx, cy, s, col):
    pts = [(cx + 16*math.sin(a)**3*s/16*16/16, cy - (13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))*s) for a in np.linspace(0, 2*math.pi, 60)]
    pts = [(cx + 16*math.sin(a)**3*s, cy - (13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))*s) for a in np.linspace(0, 2*math.pi, 60)]
    d.polygon(pts, fill=col)

def frame(i):
    t = i / FPS
    mix = (math.sin(t*1.1)+1)/2
    arr = (BG1*(1-mix) + BG2*mix).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0,0,0,0)); d = ImageDraw.Draw(ov)
    # 회전 광선
    for k in range(14):
        a0 = t*.25 + k*math.pi*2/14
        d.polygon([(W/2, 760), (W/2+2200*math.cos(a0), 760+2200*math.sin(a0)),
                   (W/2+2200*math.cos(a0+.12), 760+2200*math.sin(a0+.12))], fill=(255,255,255,22))
    # 보케
    for b in bokeh:
        yb = (b["y"] - t*60*b["s"]*2) % (H+200) - 100
        d.ellipse([b["x"]-b["r"], yb-b["r"], b["x"]+b["r"], yb+b["r"]], fill=(255,255,255,int(28+14*math.sin(t*2+b["ph"]))))
    # 파동 링 (박자마다)
    for k in range(int(t/BEAT)+1):
        age = t - k*BEAT*3
        if 0 <= age < 1.0 and k*BEAT*3 <= t:
            r = 120 + 900*ease_out(age); d.ellipse([W/2-r, 900-r, W/2+r, 900+r], outline=(255,255,255,int(90*(1-age))), width=6)
    # 풍선
    for b in balloons:
        if t < b["t0"]: continue
        y = H + 300 - (t-b["t0"])*b["v"]*1.5
        x = b["x"] + 30*math.sin(t*1.8 + b["ph"])
        draw_balloon(d, x, y, b["r"], b["col"])
    # 케이크
    cake_in = ease_out_back((t-0.15)/0.7)
    draw_cake(d, W/2, 1560 + (1-clamp(cake_in))*500, .95*max(cake_in, .01), t)
    img.alpha_composite(ov)

    # ---------- 텍스트 ----------
    L = lambda txt, p, sz, col=(255,255,255,255), st=0: text_img(txt, p, sz, col, st)
    T = BEAT
    # A: HAPPY BIRTHDAY (0 ~ 2.16s)
    if t < 2.4:
        out = 1 - clamp((t-2.0)/0.35)
        for word, t0, y, sz in (("HAPPY", .15, 560, 200), ("BIRTHDAY", .55, 790, 165)):
            s = ease_out_back((t-t0)/.5)
            put(img, L(word, LAT, sz, (255,255,255,255), 2), W/2, y, s*(0.6+.4*out), out, math.sin((t-t0)*6)*3*(1-clamp((t-t0)/1.2)))
    # B: 이름 (2.16s ~ 끝, 상단 고정)
    tb = 6*T
    if t >= tb-0.05:
        s = ease_out_back((t-tb)/.55)
        pulse = 1 + .03*math.sin(t*8)
        put(img, L("세호", KO, 300, (255,245,120,255), 7), W/2, 420, s*pulse)
        put(img, L("HAPPY BIRTHDAY", LAT, 70, (255,255,255,235), 1), W/2, 640, ease_out_back((t-tb-.25)/.5))
    # C: 진심으로 축하합니다 (4.32 ~ 6.48)
    tc, td = 12*T, 18*T
    if tc-0.05 <= t < td+0.3:
        out = 1 - clamp((t-td)/0.3)
        s = ease_out_back((t-tc)/.5)
        put(img, L("진심으로", KO, 130, (255,255,255,255), 4), W/2, 930, s*out, out)
        s2 = ease_out_back((t-tc-.18)/.5)
        put(img, L("축하합니다!", KO, 170, (255,235,100,255), 5), W/2, 1110, s2*out, out)
    # D: 응원 문구 (6.48s ~ 끝)
    if t >= td-0.05:
        s = ease_out_back((t-td)/.5)
        put(img, L("행복한 매일매일이", KO, 96, (255,255,255,255), 3), W/2, 930, s)
        s2 = ease_out_back((t-td-.2)/.5)
        put(img, L("되길 응원합니다", KO, 112, (255,235,100,255), 4), W/2, 1070, s2)
    # 반짝/하트 장식
    ov2 = Image.new("RGBA", (W, H), (0,0,0,0)); d2 = ImageDraw.Draw(ov2)
    for k in range(10):
        ph = t*2.2 + k*1.7
        a = clamp(math.sin(ph))
        cx = (k*173 + 90) % (W-120) + 60; cy = (k*389 + 150) % 1200 + 100
        star(d2, cx, cy, 18+26*a, (255,255,255,int(230*a)))
    if t >= td:
        for k in range(5):
            hy = 1260 - ((t-td)*160 + k*110) % 400
            heart(d2, 200 + k*170 + 20*math.sin(t*3+k), hy, 1.6, (255,110,160,int(220*(1-(1260-hy)/400))))
    img.alpha_composite(ov2)

    # 컨페티
    ov3 = Image.new("RGBA", (W, H), (0,0,0,0)); d3 = ImageDraw.Draw(ov3)
    for c in conf:
        age = t - c["t0"]
        if age < 0 and t > 0.5: continue
        y = c["y0"] + (t+3)*c["v"]; y = y % (H+200) - 100
        x = c["x"] + 40*math.sin(t*c["w"] + c["ph"])
        wd = c["s"]*abs(math.cos(t*c["w"]*2+c["ph"]))+3
        d3.rectangle([x-wd, y-c["s"]/2, x+wd, y+c["s"]/2], fill=c["col"]+(235,))
    # 오프닝 버스트 & 피날레 버스트
    for t0 in (0.0, 24*T):
        age = t - t0
        if 0 <= age < 1.6:
            rnd = random.Random(int(t0*10))
            for _ in range(70):
                ang = rnd.uniform(0, 6.283); sp = rnd.uniform(300, 1100)
                x = W/2 + math.cos(ang)*sp*age; y = 900 + math.sin(ang)*sp*age + 700*age*age
                col = rnd.choice([(255,230,90),(255,255,255),(110,230,255),(255,120,170),(160,255,170)])
                d3.ellipse([x-9, y-9, x+9, y+9], fill=col+(int(255*(1-age/1.6)),))
    img.alpha_composite(ov3)
    # 인/아웃 페이드
    f = 1.0
    if t < .12: f = t/.12
    if t > DUR-.3: f = (DUR-t)/.3
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32) * f
    return rgb.astype(np.uint8)

def main():
    here = os.path.dirname(os.path.abspath(OUT)) or "."
    wav = os.path.join(here, "_bgm.wav"); write_wav(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
           "-c:a", "aac", "-b:a", "192k", "-t", str(DUR), "-movflags", "+faststart", OUT]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N):
        p.stdin.write(frame(i).tobytes())
    p.stdin.close(); p.wait(); os.remove(wav)
    print("완료:", OUT)

if __name__ == "__main__":
    main()
