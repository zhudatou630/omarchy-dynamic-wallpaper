"""Bake the Winding Road plates from tokyo-night/1-winding-road (5K).

The view faces west, so sunset is the untouched original. The other seven are recoloured in
layers (sky, hills, road), with still light trails at night. Coordinates are in 1920 x 1080 units.
"""
import argparse
import shutil
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from nightfall import grade, mix, root, smooth

W, H = 5120, 2880
k = W/1920
# Stops for each ramp: height for the sky, the original's brightness for the rest.
SKY, LAND, FAR, WAY = [0, 180, 340, 440, 500], [12, 30, 50, 72, 98, 130, 170, 215], [50, 110, 180], [15, 45, 85, 130, 190]
PLATES = {
    'Dawn': dict(sky='3d5a86 6f86ab c3a5b5 f0bfae f6d3b8', cloud='a892ab f7c9b8', land='1b2436 2b3448 43465a 6a5e6a 9c7f7c c9a38f ecc7a8 fbe2c6',
                 far='7a7f9c b9a3ae f0cdba', way='3c4358 585d74 837f90 b3a3a8 e6cfc3', line='fbe3cf', mist=.62, sign=.7),
    'Morning': dict(sky='4a86b8 7fb0d0 b9d6dd e3ece0 f3f0df', cloud='c3d6e0 fdfaf0', land='1d3236 2b4a44 446350 66805a 92a16c bcc08a dfdcb0 f7f1d2',
                    far='6f95a3 a9c2c2 e3e8d6', way='4c5560 686f78 878c90 a9aba9 d0cfc6', line='fbf6e4', mist=.42, sign=1),
    'Noon': dict(sky='24648f 4f93b4 9cc4cb dcdfc9 f2e2bd', cloud='d5dcd0 fff3da', land='192a2d 273f38 3d563f 5b6f45 868d56 b5a86c dac78f f6e6b9',
                 far='62828c 9db1ab dcd8bd', way='50565f 6b7077 868a8d a5a6a4 c9c6bd', line='fbf3d8', sign=1),
    'Golden-Hour': dict(sky='3f6f93 7c9aa0 d3b98a f2cc83 fbe0a0', cloud='d9a870 ffe6b0', land='2a2729 463a33 6c503b 98704a c49257 e2b270 f5d596 ffedc2',
                        far='94837a cfae88 f6d9a4', way='4a4644 6b625a 94836c c6a67a f3d19a', line='fff0c0', mist=.10, sign=1, sun='fff0b0'),
    'Twilight': dict(sky='141f52 2a3a7a 5d5596 b06f93 e89a80', cloud='4a4a8a d98a92', land='0a0f28 131a3c 212852 373a6c 57507f 7d658c a9829a d9a79c',
                     far='3b3f74 745f8e c98f95', way='10173a 1d2650 333a6c 585686 8f7a98', line='c9b0c0', mist=.12, stars=.25, cars=.8, sun='ffb07a'),
    'Nightfall': dict(sky='081030 0f1d4a 1d3366 35508a 5a78a8', cloud='223a6c 7d98c4', land='050a18 0a1428 12203e 1d3058 2e4674 486392 6d89b4 9ab2d2',
                      far='182c54 24406e 38568a', way='0a1226 14203c 223458 3a5280 6380ac', line='a9bede', mist=.20, stars=.8, cars=1),
    'Midnight': dict(sky='040818 080f2a 111c42 1c2a56 2b3b68', cloud='16224a 3b4a7c', land='03050d 060b1a 0c142c 141f42 202e58 324270 4a5c8c 6a7caa',
                     far='0e1836 17234a 24325e', way='060a18 0c1428 162240 26365e 40527c', line='7f8fb8', mist=.12, stars=1, cars=.6),
}


def rgb(h):
    return np.array(list(bytes.fromhex(h)), 'f')


def ramp(value, stops, colours):
    return grade(value, dict(zip(stops, map(rgb, colours.split()))))


def blur(a, radius):
    # Radius in 1920 x 1080 units. Wide blurs run on a smaller copy.
    d = max(1, int(radius*k//6))
    small = cv.resize(a, (W//d, H//d), interpolation=cv.INTER_AREA) if d > 1 else a
    small = cv.GaussianBlur(small, (0, 0), radius*k/d)
    return cv.resize(small, (W, H), interpolation=cv.INTER_CUBIC) if d > 1 else small


def area(*polygons):
    m = np.zeros((H, W), 'uint8')
    for p in polygons:
        cv.fillPoly(m, [np.round(np.array(p)*k).astype('int32')], 1)
    return m.astype('f')


def skyline(light):
    """Snap a traced ridge to the strongest drop in brightness, as one unbroken line (half resolution)."""
    w, h, s = W//2, H//2, k/2
    light = cv.GaussianBlur(cv.resize(light, (w, h), interpolation=cv.INTER_AREA), (0, 0), 1.2)
    px = [0, 150, 290, 320, 460, 545, 590, 700, 760, 800, 895, 950, 1030, 1150, 1210, 1345, 1420, 1520, 1570, 1610, 1690, 1730, 1800, 1920]
    py = [392, 395, 380, 380, 418, 402, 405, 455, 457, 456, 472, 467, 480, 470, 482, 490, 479, 490, 483, 486, 469, 469, 445, 402]
    reach = 14
    offset = np.arange(-reach, reach+1)[:, None]
    column = np.arange(w)[None]
    rows = np.round(np.interp(column/s, px, py)*s).astype(int)+offset
    # The far ridge is faint where it meets the left hill: trust the trace there.
    trust = np.where((column/s > 690) & (column/s < 830), 9., .6)
    cost = light[rows+2, column]-light[rows-2, column]+trust*np.abs(offset)
    back = np.zeros_like(rows)
    for i in range(1, w):
        for j in range(2*reach+1):
            step = rows[j, i]-rows[0, i-1]
            lo, hi = max(step-2, 0), min(step+3, 2*reach+1)
            if lo >= hi:
                cost[j, i] = 1e6
                continue
            back[j, i] = lo+int(np.argmin(cost[lo:hi, i-1]))
            cost[j, i] += cost[back[j, i], i-1]
    j, line = int(np.argmin(cost[:, -1])), np.zeros((1, w), 'f')
    for i in range(w-1, -1, -1):
        line[0, i] = rows[j, i]
        j = back[j, i]
    return cv.resize(cv.GaussianBlur(line, (0, 0), 1), (W, 1), interpolation=cv.INTER_LINEAR)*2


def spline(points, n=2600):
    p = np.array(points, 'f8')
    p = np.vstack([2*p[0]-p[1], p, 2*p[-1]-p[-2]])
    t = np.linspace(0, len(p)-3-1e-9, n)
    i = t.astype(int)
    f = (t-i)[:, None]
    a, b, c, d = p[i], p[i+1], p[i+2], p[i+3]
    return .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f**2+(3*b-a-3*c+d)*f**3)


def draw(curve, power, width):
    m = np.zeros((H, W), 'uint8')  # OpenCV only antialiases 8-bit images
    q = np.round(curve*k*16).astype(int)
    for i in range(len(q)-1):
        if abs(q[i, 0]) < 16*2*W:
            cv.line(m, tuple(map(int, q[i])), tuple(map(int, q[i+1])), round(255*power[i]), max(1, round(width[i]*k)), cv.LINE_AA, 4)
    return m.astype('f')/255


# Left line, centre dashes and right line of the road, traced from near to far at matching places.
EDGES = np.array([
    [(-400, 1104), (250, 1190), (1270, 1260)], [(0, 1048), (620, 1092), (1395, 1080)], [(500, 976), (960, 994), (1465, 985)],
    [(900, 915), (1180, 933), (1507, 905)], [(1120, 880), (1300, 893), (1492, 863)], [(1215, 856), (1345, 862), (1440, 839)],
    [(1236, 838), (1326, 842), (1365, 820)], [(1210, 822), (1275, 826), (1310, 808)], [(1170, 809), (1235, 812), (1285, 798)],
    [(1159, 798), (1224, 800), (1288, 788)], [(1180, 784), (1245, 785), (1320, 774)], [(1250, 768), (1305, 766), (1365, 761)],
    [(1325, 752), (1352, 753), (1388, 749)], [(1336, 743), (1362, 744), (1380, 740)], [(1310, 733), (1335, 734), (1345, 732)],
    [(1200, 720), (1200, 718), (1200, 716)], [(1115, 711), (1118, 709), (1121, 706.5)], [(1086, 700), (1096, 699.5), (1106, 698.5)],
    [(1094, 690), (1100, 690.5), (1108, 691)], [(1138, 683.5), (1140, 683), (1142, 682.5)]], 'f8')
BEYOND = [(1326, 625), (1280, 613), (1258, 601), (1212, 592), (1238, 584), (1240, 579), (1214, 571), (1240, 562), (1272, 556)]
# Place across the road (0 left line, 1 centre, 2 right line) and brightness of each lamp.
TAIL = [(1.24, .9), (1.40, .75), (1.33, .30), (1.58, .55), (1.71, .45), (1.65, .2)]
HEAD = [(.30, .85), (.47, .95), (.38, .35), (.62, .5), (.74, .4), (.55, .22)]


def trails(lamps):
    out = np.zeros((H, W), 'f')
    for place, power in lamps:
        i = int(place)
        curve = spline(EDGES[:, i]*(1-place+i)+EDGES[:, i+1]*(place-i))
        size = np.clip((curve[:, 1]-676)/404, .012, 1)
        out = np.maximum(out, draw(curve, power*(.35+.65*size**.4), 2.1*size))
    return out


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('source', type=Path, nargs='?', default=Path('/usr/share/omarchy/themes/tokyo-night/backgrounds/1-winding-road.webp'))
source = parser.parse_args().source
art = np.asarray(Image.open(source).convert('RGB')).astype('f')
if art.shape != (H, W, 3):
    raise ValueError('Expected the 5120 x 2880 Winding Road original')
y, x = np.mgrid[:H, :W].astype('f')/np.float32(k)
r, g, b = art.transpose(2, 0, 1)
light = .32*r+.53*g+.15*b

# ---- What is where
sky = (1-smooth(-2.4, 2.4, y*np.float32(k)-skyline(light+.5*r))).astype('f')
left = [(0, 1015), (500, 948), (800, 903), (1050, 886), (1190, 858), (1226, 845), (1226, 832), (1180, 818), (1157, 803), (1165, 790),
        (1200, 778), (1280, 765), (1335, 750), (1338, 742), (1310, 732), (1200, 720), (1120, 712), (1084, 700), (1084, 692), (1110, 686), (1140, 683)]
right = [(1112, 692), (1110, 699), (1150, 711), (1310, 726), (1370, 735), (1395, 747), (1385, 757), (1340, 770), (1296, 785), (1290, 797),
         (1310, 808), (1380, 822), (1500, 834), (1580, 850), (1640, 868), (1700, 905), (1740, 950), (1765, 1010), (1790, 1080)]
way = blur(area(left+right+[(0, 1080)]), 1)
kerb = blur(area([(1500, 834), (1600, 850), (1660, 866), (1720, 903), (1765, 945), (1800, 985), (1845, 1040), (1865, 1080), (1790, 1080),
                  (1765, 1010), (1740, 950), (1700, 905), (1640, 868), (1580, 850)], [(1780, 829), (1797, 829), (1797, 946), (1780, 946)]), .75)
sign = area([(1711, 780), (1738, 780), (1738, 810), (1711, 810)])
line = way*smooth(9, 30, light-blur(light, 11))*smooth(-60, 10, g-b+.25*r)
# Clouds are redder than the sky around them. Average the sky with the sky only.
cloud = smooth(4, 58, r-blur(r*sky, 75)/np.maximum(blur(sky, 75), 1e-3))*sky
wisp = smooth(-22, 45, light-blur(light*sky, 30)/np.maximum(blur(sky, 30), 1e-3))
far = smooth(62, 118, blur(light, 22))*smooth(660, 500, y)
pool = np.exp(-((y-585)/62)**2)*smooth(38, 105, blur(light, 9))*(1-sky)
puffs = cv.GaussianBlur(np.random.default_rng(8).normal(size=(180, 320)).astype('f'), (0, 0), 16, sigmaY=2.2)
pool *= .72+.28*np.clip(cv.resize(puffs, (W, H), interpolation=cv.INTER_CUBIC)*14, -1, 1)
rng = np.random.default_rng(11)
stars = np.zeros((H, W), 'uint8')
for sy, sx, glow in zip(rng.random(1100)**1.4*470*k, rng.random(1100)*W, 60+195*rng.random(1100)**5):
    cv.circle(stars, (int(sx*16), int(sy*16)), int(16*(.8+glow/255)), int(glow), -1, cv.LINE_AA, 4)
stars = stars*smooth(480, 250, y)*(1-cloud)*(sky > .99)

tail, head = (trails(lamps)*way*(1-.15*line) for lamps in (TAIL, HEAD))
beyond = draw(spline(BEYOND, 500), np.full(500, .4), np.full(500, .7))
glow = np.zeros_like(art)
for lamps, core, halo in ((tail, 'ff5136', 'ff2414'), (head, 'ffeecb', 'ffa84c')):
    glow += lamps[..., None]*rgb(core)
    # The light spills over the asphalt first, then faintly over the verges.
    for radius, gain in ((2.5, .55), (11, .8), (44, 1.1)):
        glow += (blur(lamps, radius)*gain*(.30+.70*way)*(1-sky))[..., None]*rgb(halo)
glow += (beyond*.7+blur(beyond, 3)*1.1)[..., None]*rgb('ffc07a')


def paint(p):
    lo, hi = map(rgb, p['cloud'].split())
    heaven = mix(ramp(y, SKY, p['sky']), lo+(hi-lo)*wisp[..., None], cloud*.9)
    heaven += (stars*p.get('stars', 0))[..., None]*np.array([.86, .92, 1], 'f')
    if 'sun' in p:
        # It goes down where the original leaves it.
        heaven = mix(heaven, rgb(p['sun']), np.exp(-((x-1560)/620)**2-((y-500)/120)**2)*.55)
    tarmac = ramp(light, WAY, p['way'])
    land = mix(ramp(light, LAND, p['land']), ramp(light, FAR, p['far']), far*.72)
    land = mix(land, tarmac*1.22, kerb*.8)
    out = mix(land, mix(tarmac, rgb(p['line']), line*.9), way)
    if 'sign' in p:
        out = mix(out, ramp(light, [25, 60, 95], '26221e d98f22 f6b73c')*p['sign'], sign)
    # Mist pools on the valley floor.
    out = mix(out, rgb(p['far'].split()[2]), pool*p.get('mist', 0))
    return mix(out, heaven, sky)+glow*p.get('cars', 0)


out_dir = root/'road'
out_dir.mkdir(exist_ok=True)
shutil.copyfile(source, out_dir/'Sunset.webp')
# Stochastic rounding with shared RGB noise keeps the skies free of bands.
noise = np.random.default_rng(42).random((H, W, 1), dtype='f')
for name, p in PLATES.items():
    plate = paint(p)
    assert np.isfinite(plate).all()
    path = out_dir/f'{name}.webp'
    Image.fromarray(np.clip(plate+noise, 0, 255).astype('uint8')).save(path, lossless=True, quality=20, method=2)
    print(f'{path.name} {path.stat().st_size/2**20:.1f} MiB', flush=True)
