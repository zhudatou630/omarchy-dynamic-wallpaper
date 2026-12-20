"""Bake a standalone blue-hour study from the original 5K Liftoff painting."""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def grade(value, stops):
    # Interpolate between painted colours, not between different silhouettes.
    return np.stack([np.interp(value, list(stops), channel).astype('f')
                     for channel in zip(*stops.values())], axis=-1)


def mix(a, b, weight):
    return a + (b-a)*weight[..., None]


def register(rgb):
    # Match the daylight silhouette used by Twilight and Midnight. Offsets in
    # source pixels, measured at the nose, fins, booster and tower crossbeam.
    y, x = np.mgrid[600:1700, 2280:2740].astype('f')
    ship = smooth(610, 700, y)*(1-smooth(990, 1340, y))*(1-smooth(55, 120, abs(x-2516)))
    tower = smooth(1370, 1440, y)*(1-smooth(1510, 1650, y))*(1-smooth(105, 190, abs(x-2500)))
    dx = ship*np.clip((x-2503)*.08, -2, 3) + tower*1.5
    dy = -ship*2 + tower*2.5
    rgb[600:1700, 2280:2740] = cv.remap(rgb, x+dx, y+dy, cv.INTER_LINEAR)


def skylight(rgb, light, x, y):
    r, g, b = rgb.transpose(2, 0, 1)
    ambient = grade(light, {
        0: (4, 7, 16), 24: (10, 15, 30), 50: (19, 32, 56), 85: (34, 56, 90),
        115: (48, 77, 117), 145: (72, 103, 148), 180: (114, 139, 173),
        215: (175, 177, 191), 255: (221, 216, 217)})
    # The purple bounce light in the painting separates smoke from clear sky.
    shadow = smooth(28, 99, b-g)*smooth(12, 65, light)
    ambient += shadow[..., None]*np.array([9, 0, 5], 'f')
    zenith = (1-smooth(0, 1380, y)) * (1-.45*smooth(110, 205, light))
    ambient *= 1-zenith[..., None]*np.array([.85, .62, .45], 'f')
    rim = smooth(126, 220, light)*np.exp(-((y-990)/700)**2)
    ambient += rim[..., None]*np.array([38, 0, -16], 'f')
    # The last light is strongest on the seaward (right) side of the clouds.
    dusk = smooth(45, 154, r-b)*smooth(1900, 4800, x)*np.exp(-((y-880)/820)**2)
    ambient += dusk[..., None]*np.array([23, 3, 0], 'f')

    # Last skylight over the sea. Fade it out over the banks of smoke.
    gap = smooth(1780, 2000, x)*(1-smooth(3120, 3590, x)) + .66*(1-smooth(125, 320, x))
    sky = grade(y, {820: (0, 0, 0), 1220: (-24, 1, 13), 1360: (-24, 9, 17),
                    1450: (3, 12, 14), 1540: (74, 24, 9), 1600: (132, 43, -4),
                    1690: (0, 0, 0)})
    horizon = (.09+.91*gap) * smooth(77, 132, light)
    ambient += horizon[..., None]*sky
    return ambient


def nightfall(rgb):
    rgb = rgb.astype('f')
    register(rgb)
    y, x = np.ogrid[:2880, :5120]
    y, x = y.astype('f'), x.astype('f')
    r, g, b = rgb.transpose(2, 0, 1)
    light = .32*r + .53*g + .15*b
    ambient = skylight(rgb, light, x, y)

    # Grade the plume and reflected light separately from the exposed sky.
    fire = grade(light, {
        0: (5, 6, 14), 30: (23, 18, 30), 65: (86, 45, 53), 100: (191, 81, 52),
        135: (253, 135, 62), 170: (255, 188, 102), 205: (255, 228, 166),
        242: (255, 250, 225), 255: (255, 255, 246)})
    plume = np.exp(-((x-2490)/895)**2-((y-2010)/332)**2)
    reflection = np.exp(-((x-2490)/505)**2)*smooth(2110, 2360, y)
    heat = (plume + (1-plume)*reflection) * smooth(20, 107, light)
    # Separate the white-hot core from the bright sky between the tower struts.
    axis = 2506 - .044*(y-1350)
    jet = (1-smooth(32, 90, abs(x-axis)))*smooth(1336, 1350, y)*(1-smooth(1770, 1960, y))
    core = jet * smooth(192, 221, light+96*smooth(1520, 1700, y))
    heat = np.maximum(heat, core)
    out = mix(ambient, fire, heat)
    # Scatter light from the exhaust only, never from the rocket silhouette.
    small = cv.resize(core, (640, 360), interpolation=cv.INTER_AREA)
    spill = cv.resize(cv.GaussianBlur(small, (0, 0), 5), (5120, 2880), interpolation=cv.INTER_CUBIC)
    out += (spill*(1-core))[..., None]*np.array([133, 59, 15], 'f')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames', type=Path, nargs='?', default=root/'frames')
    frames = parser.parse_args().frames
    with Image.open(frames/'tokyo-night--0-liftoff.webp') as image:
        if image.size != (5120, 2880):
            raise ValueError('Expected the 5120 × 2880 Liftoff original')
        rgb = nightfall(np.asarray(image.convert('RGB')))
    assert np.isfinite(rgb).all()
    # The unlit hull stays darker than the sky; the exhaust stays brighter.
    assert rgb[820, 2515].mean() < rgb[820, 2440].mean() < rgb[1510, 2500].mean()
    # Stochastic rounding with shared RGB noise avoids coloured speckles.
    noise = np.random.default_rng(42).random(rgb.shape[:2], dtype='f')
    out = Image.fromarray(np.clip(rgb+noise[..., None], 0, 255).astype('uint8'))
    previews = root/'previews'
    previews.mkdir(exist_ok=True)
    out.save(previews/'Nightfall-5K.png', compress_level=3)
    out.resize((1600, 900), Image.Resampling.LANCZOS).save(previews/'Nightfall.png')
