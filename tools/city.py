"""Bake the City Window plates and light masks from nord/0-city-view (11 flat colours, 4K).

The plates carry colour only. qml/city.frag adds everything that follows the sun:
the glow on the horizon and the shadows on the floor. Keep the times, sky and beam
colours in step with qml/City.qml. Coordinates are in 1920 x 1080 units.
"""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
W, H, k = 3840, 2160, 2
NORD = ['2E3440', '3B4252', '434C5E', '4C566A', '5E81AC', '81A1C1', '88C0D0', '8FBCBB', 'D8DEE9', 'E5E9F0', 'ECEFF4']
# Colours at palette ranks 0, 4, 5, 6, 8, 10 (sky) and 0, 3, 4, 6, 8, 10 (town, room).
SKY, SOLID = [0, 4, 5, 6, 8, 10], [0, 3, 4, 6, 8, 10]
PLATES = {
    'Dawn': dict(sky='2b3654 33486f 62708f a98f9c efab90 ffd2a6', town='1d2740 303a56 4e5674 7d728a c0909a dba292',
                 room='1a1c2a 2c2b3b 6a5c70 b98a86 e8ab95 ffc9a4', lamps=.35, book=.25),
    'Morning': dict(sky='3f6076 3c86b8 78b3d2 b5d8dc eef0e6 fffaf0', town='3a566b 567284 85a5b5 b0c8cd d0dcd6 e8ece2',
                    room='2c303d 444855 8d9199 cfcdc0 ece6d4 fff8e6', lamps=0, book=0),
    'Noon': dict(sky='345264 1f6f9e 4d9dbb a5cdc9 f3e3c4 fff6e0', town='2f4a58 4b6a74 7fa0a5 a9bfb8 d0cdb4 e9dcc0',
                 room='2b2a33 4a4248 a58a6c e0c394 f2dab0 fff0cf', lamps=0, book=0),
    'Golden-Hour': dict(sky='4a4a50 3f6a8a 8d9a94 cbb48c f7c673 fff0b8', town='3a3436 57494a 8a7468 bd9870 dfb27a f8cd86',
                        room='261f26 46343a 99683f e0a055 f2c078 ffdf9c', lamps=0, book=0),
    'Sunset': dict(sky='32184c 4a2a78 a23a86 d8558a ff7a5c ffd36e', town='1f1234 361c4c 6a2f72 a84480 d86474 ff9460',
                   room='170f26 2c1938 6e2f6c c44c78 e87468 ffa268', lamps=.35, book=.25),
    'Twilight': dict(sky='101a40 16245c 33408a 6a5a9c c77490 ff9c74', town='0d1430 18204a 27316a 45468a 74588e a06a90',
                     room='0d1020 181c36 333d72 5c629c 8a78a0 c08aa0', lamps=.75, book=.75, afterglow=('ff7060', .22)),
    'Nightfall': dict(sky='0a1430 0e1c46 1b3266 2c4a80 44689a 7fa0c4', town='080e22 101a38 182850 24396a 34507f 486690',
                      room='090c18 121829 2a3a60 48618c 6e88ae 9db2cf', lamps=1, book=1, afterglow=('6f9bd0', .10)),
    'Midnight': dict(sky='05070f 0a1130 111b42 182650 1f2e5c 2d3e70', town='060812 0f1528 121b38 1e2b52 24325c 30406c',
                     room='080910 151a2a 232c48 455678 62749a 8d9cb8', lamps=1, book=.7, afterglow=('6a4a60', .22)),
}


def smooth(a, b, v):
    t = np.clip((v-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def rgb(h):
    return np.array(list(bytes.fromhex(h)), 'f')


def mix(a, b, w):
    return a+(b-a)*w[..., None]


def blur(a, s):
    return cv.GaussianBlur(a, (0, 0), s)


def area(*polygons):
    m = np.zeros((H, W), 'uint8')
    for p in polygons:
        cv.fillPoly(m, [np.array(p, 'int32')*k], 1)
    return m.astype(bool)


def components(mask):
    n, label, stats, _ = cv.connectedComponentsWithStats(mask.astype('uint8'), connectivity=8)
    size = stats[:, cv.CC_STAT_AREA].copy()
    size[0] = 1 << 30
    return n, label, size


def streaks(seed, sx, sy):
    g = cv.GaussianBlur(np.random.default_rng(seed).normal(size=(H//k, W//k)).astype('f'), (0, 0), sigmaX=sx, sigmaY=sy)
    return cv.resize(g/g.std(), (W, H), interpolation=cv.INTER_LINEAR)


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('source', type=Path, nargs='?', default=Path('/usr/share/omarchy/themes/nord/backgrounds/0-city-view.webp'))
src = np.asarray(Image.open(parser.parse_args().source).convert('RGB'))
if src.shape != (H, W, 3):
    raise ValueError('Expected the 3840 x 2160 City View original')
rank, best = np.zeros((H, W), 'uint8'), np.full((H, W), 1e9, 'f')
for i, colour in enumerate(NORD):
    d = ((src-rgb(colour))**2).sum(-1)
    rank[d < best] = i
    best = np.minimum(best, d)
if best.max():
    raise ValueError('Expected only the 11 Nord colours')
y, x = np.mgrid[:H, :W].astype('f')/k

# ---- What is where
girl = [(500, 548), (515, 534), (537, 525), (552, 526), (568, 535), (585, 538), (600, 549), (608, 563), (613, 588),
        (607, 625), (600, 646), (580, 652), (567, 657), (554, 685), (566, 725), (578, 770), (588, 828), (612, 826),
        (640, 815), (672, 794), (684, 786), (697, 785), (711, 803), (778, 760), (800, 792), (815, 804), (828, 852),
        (400, 852), (440, 838), (452, 800), (460, 755), (472, 715), (490, 680), (498, 660), (497, 645), (486, 644),
        (478, 630), (478, 618), (470, 612), (467, 640), (468, 678), (462, 660), (459, 630), (461, 600), (467, 570),
        (472, 553), (482, 547)]
pen = [(633, 760), (638, 760), (674, 792), (670, 796)]
cat = [(1127, 852), (1128, 800), (1131, 782), (1138, 783), (1144, 793), (1158, 793), (1168, 783), (1173, 818),
       (1185, 815), (1250, 818), (1270, 825), (1285, 840), (1300, 864), (1127, 864)]
pillow = [(280, 800), (300, 806), (330, 815), (365, 835), (395, 853), (280, 853)]
note = area([(945, 694), (992, 701), (983, 760), (938, 752)])
figures = area(girl, pen, cat)
mullions = ((x > 791) & (x < 829)) | ((x > 1349) & (x < 1385))
glass = area([(306, 291), (1670, 291), (1672, 560), (1682, 850), (286, 850), (299, 560)])
glass &= ~mullions & ~figures & ~area(pillow) & ~note
ridge = np.interp(x[0], [300, 405, 409, 445, 448, 620, 790, 890, 930, 960, 1010, 1060, 1130, 1200, 1260, 1350, 1390, 1440, 1490, 1540, 1600, 1672],
                  [534, 534, 547, 547, 568, 597, 597, 601, 609, 617, 607, 604, 611, 617, 606, 607, 611, 621, 636, 621, 604, 591]).astype('f')
slats = (y > 50) & (y < 284) & (x > 312) & (x < 1668) & ~mullions & (rank >= 4)
sky, town = (glass & (y < ridge)) | slats, glass & (y >= ridge)
room = ~(sky | town)

# Small bright specks are lamps below the ridge and stars above it. By day both go out.
n, label, size = components(rank >= 5)
_, label4, size4 = components(rank >= 4)
near = cv.dilate(figures.astype('uint8'), np.ones((9, 9), 'uint8')).astype(bool)
lamp = town & ~near & (y > ridge+22) & (size < 260)[label]
calm = cv.medianBlur(rank, 41)
meteor = area([(1056, 316), (1200, 358), (1198, 368), (1056, 328)]) & (rank >= 8)
star = sky & (y > 290) & (y < 470) & (rank >= 6) & (calm <= 5) & (size < 40)[label] | meteor
quiet = cv.morphologyEx(rank, cv.MORPH_OPEN, np.ones((7, 7), 'uint8'))
base = np.where(town & ((size4 < 300)[label4] | (size < 260)[label]), np.minimum(quiet, 4), rank)
base = np.where(star, np.minimum(calm, 5), base).astype('uint8')
tone = base.astype('f')/10
order = np.random.default_rng(3).permutation(n)/n
tints = np.stack([rgb(c) for c in ['ffd48a', 'ffc070', 'ffe6b8', 'ffa65c', 'a9d4ff']])
pick = np.random.default_rng(7).choice(5, n, p=[.4, .25, .2, .1, .05])


def lut(colours, ranks):
    c = np.stack([rgb(h) for h in colours.split()])
    return np.stack([np.interp(np.arange(11), ranks, c[:, i]) for i in range(3)], -1).astype('f')


def paint(p):
    c = p['sky'].split()
    # The brightest patch of the original has a spire-shaped edge. Fold it into the cloud around it.
    c[5] = bytes((rgb(c[4])+(rgb(c[5])-rgb(c[4]))*.10).astype('uint8')).hex()
    heaven = lut(' '.join(c), SKY)
    out = lut(p['room'], SOLID)[base]
    out[town] = lut(p['town'], SOLID)[base[town]]
    out[sky] = heaven[base[sky]]
    if 'afterglow' in p:
        colour, power = p['afterglow']
        w = np.exp(-((x-1500)/520)**2-((y-575)/170)**2)*power*~room
        out = mix(out, rgb(colour)*(.45+.55*tone[..., None]), w*(1-.6*(tone > .75)))
    out = mix(out, heaven[6]*np.ones_like(out), np.exp(-((y-ridge)/60)**2)*town*.35)
    # Reading light by the book: the warm note that stays when the sun has gone.
    r = np.hypot((x-742)/1.25, y-800)
    out += ((np.exp(-(r/60)**2)*.55+np.exp(-(r/190)**2)*.30)*room*p['book'])[..., None]*rgb('ff9d4a')*(.45+1.1*tone[..., None])
    if p['lamps']:
        on = lamp & (order[label] < p['lamps'])
        light = np.where(on[..., None], tints[pick[label]]*(.45+.055*rank)[..., None], 0).astype('f')
        out = np.where(on[..., None], np.maximum(out, light), out)
        halo = blur(light, 5*k)*.8+blur(light, 22*k)*.9
        halo[room] *= .12
        out += halo
        out[star] += float(smooth(.6, 1, p['lamps']))*(rgb('d6e0fa')-out[star])
    return out


def save(name, a):
    assert np.isfinite(a).all() and a.shape == (H, W, 3)
    Image.fromarray(np.clip(a+.5, 0, 255).astype('uint8')).save(out_dir/f'{name}.webp', lossless=True, quality=60, method=4)


out_dir = root/'city'
out_dir.mkdir(exist_ok=True)
for name, p in PLATES.items():
    save(name, paint(p))

# ---- Masks. Each channel holds one thing above the sill and another on the floor below it.
floor = y >= 860
below = smooth(-6, 6, y-ridge)
opening = (glass | slats | note).astype('f')
take = ~room*(.10+.90*smooth(.42, .62, tone))*(1-.85*below)
jitter = np.repeat(np.random.default_rng(5).normal(0, 3.2, 361), 3*k)[:H].astype('f')[:, None]*np.ones((1, W), 'f')
cloud = sky*np.clip(tone*5-3, 0, 1)  # ranks 6 to 8
save('Mask-Window', 255*np.dstack([opening, np.where(floor, .5+jitter/32, take), cloud]).clip(0, 1))

grain = .6*streaks(21, 46, 1.1)+.6*streaks(22, 110, 3.5)
g = cv.GaussianBlur(np.random.default_rng(9).normal(size=(H//2, W//2)).astype('f'), (0, 0), sigmaX=70, sigmaY=1.3)
boards = blur(np.digitize(cv.resize(g/g.std(), (W, H)), [-1.1, -.2, .9]).astype('f')/3, .8)
spill = blur((glass | slats).astype('f'), 45*k)*room
catch = room*smooth(860, 872, y)*(1-.55*smooth(880, 1090, y))*(.70+.42*boards)
save('Mask-Floor', 255*np.dstack([np.where(floor, np.maximum(tone, boards), .5+grain/8), spill, catch/1.2]).clip(0, 1))
print(*sorted(f'{f.name} {f.stat().st_size/2**20:.1f} MiB' for f in out_dir.glob('*.webp')), sep='\n')
