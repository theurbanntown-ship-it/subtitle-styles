"""Sub 12 "yellow extrude": 1-2 spoken words per card, UPPERCASE Montserrat Black in pale yellow #F9DE75 with a thin black
outline and a hard black extruded shadow down-left, tight tracking, centred at chest height. The whole card cuts in on its
first word (no animation) and holds until the next card. From an Instagram talking-head reel (2026-12-06).
Usage: python -E -P sub12_captions.py edit.mp4 words.txt out.mp4|out.mov [--y 1520] [--max 2]
Cards are grouped automatically: max 2 words / 13 letters, breaks at punctuation and pauses. --y = baseline.
"""
import argparse, os, re, subprocess, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fontkit import font as kfont

ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("words"); ap.add_argument("out")
ap.add_argument("--y", type=int, default=1520); ap.add_argument("--max", type=int, default=2)
a = ap.parse_args()
W, H = 1080, 1920
YELLOW, BLACK = (249, 222, 117, 255), (0, 0, 0, 255)
SIZE, TRACK = 74, -0.05           # px, em (letters nearly touch, as in the reference)
STROKE, EXTRUDE = 3, 6            # outline px; shadow steps down-left px
MAXW = 960
f0 = kfont("Montserrat[wght].ttf", SIZE); f0.set_variation_by_axes([900])

words = [(float(p[0]), float(p[1]), p[2].strip()) for p in (l.split(None, 2) for l in open(a.words, encoding="utf-8")) if len(p) == 3]
cards, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    nxt = words[i + 1] if i + 1 < len(words) else None
    letters = sum(len(x[2]) for x in cur) + (len(nxt[2]) if nxt else 0)
    if not nxt or len(cur) >= a.max or letters > 13 or re.search(r"[.,!?;:]$", w[2]) or nxt[0] - w[1] > 0.3:
        cards.append(cur); cur = []
spans = []                         # (start, end, TEXT)
for i, c in enumerate(cards):
    end = min(cards[i + 1][0][0] if i + 1 < len(cards) else 1e9, c[-1][1] + 0.6)
    spans.append((c[0][0], end, re.sub(r"[^\w' ]", "", " ".join(x[2] for x in c)).upper()))

def render(text):
    f = f0
    adv = lambda f: [f.getlength(ch) + TRACK * f.size for ch in text]
    if sum(adv(f)) > MAXW: f = kfont("Montserrat[wght].ttf", int(SIZE * MAXW / sum(adv(f)))); f.set_variation_by_axes([900])
    xs, x = [], (W - sum(adv(f))) / 2
    for ch, d in zip(text, adv(f)): xs.append(x); x += d
    y = a.y - f.getmetrics()[0]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for s in range(EXTRUDE, 0, -1):                      # solid extruded shadow
        for ch, x in zip(text, xs): d.text((x - s, y + s), ch, font=f, fill=BLACK, stroke_width=STROKE, stroke_fill=BLACK)
    for ch, x in zip(text, xs): d.text((x, y), ch, font=f, fill=BLACK, stroke_width=STROKE, stroke_fill=BLACK)
    for ch, x in zip(text, xs): d.text((x, y), ch, font=f, fill=YELLOW)
    return im.tobytes()

ALPHA = a.out.lower().endswith(".mov")
probe = lambda *e: subprocess.run(["ffprobe", "-v", "error", *e, a.inp], capture_output=True, text=True).stdout.strip()
fps = eval(probe("-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0").split()[0].strip(","))
dur = float(probe("-show_entries", "format=duration", "-of", "csv=p=0").split()[0].strip(","))
base_in = ["-f", "lavfi", "-i", f"color=c=black@0.0:s={W}x{H}:r={fps},format=rgba"] if ALPHA else ["-i", a.inp]
enc = (["-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16"] if ALPHA
       else ["-map", "0:a?", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-c:a", "copy"])
proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", *base_in, "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                         "-filter_complex", f"[0:v][1:v]overlay=0:0:shortest=1,format={'yuva444p10le' if ALPHA else 'yuv420p'}[v]", "-map", "[v]", *enc, a.out],
                        stdin=subprocess.PIPE)
blank, cache = bytes(W * H * 4), {}
for n in range(round(dur * fps)):
    t = n / fps
    sp = next((s for s in spans if s[0] <= t < s[1]), None)
    if not sp: proc.stdin.write(blank); continue
    if sp not in cache: cache.clear(); cache[sp] = render(sp[2])
    proc.stdin.write(cache[sp])
proc.stdin.close(); proc.wait(); print("done", a.out, proc.returncode)
