"""CPU-only Nightfall V2. Masks and registration are specific to the 5K plates."""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from nightfall import grade, mix, register, root, smooth

SIZE = (5120, 2880)
y, x = np.ogrid[:2880, :5120]
y, x = y.astype('f'), x.astype('f')


def palette(t, stops):
    # Art-direct the stops in sRGB, interpolate in CIELAB, light in linear RGB.
    colors = np.array([list(bytes.fromhex(c)) for c in stops.values()], 'f')/255
    lab = cv.cvtColor(colors[None], cv.COLOR_RGB2Lab)[0]
    ramp = grade(t, dict(zip(stops, lab)))
    return cv.cvtColor(ramp, cv.COLOR_Lab2LRGB)


def scatter(field, scale, radius):
    small = cv.resize(field, (SIZE[0]//scale, SIZE[1]//scale), interpolation=cv.INTER_AREA)
    blurred = cv.GaussianBlur(small, (0, 0), radius/scale)
    return cv.resize(blurred, SIZE, interpolation=cv.INTER_LINEAR)


def atmosphere(light, red, blue):
    # Shade the sky behind the high cloud banks; retain their painted rim light.
    altitude = 1-smooth(0, 1460, y)
    diffuse = light*(1-altitude*(.45-.30*smooth(95, 190, light)))
    air = palette(diffuse, {0:'040912', 23:'0b1124', 40:'0e2048', 62:'113567',
                            90:'1a5286', 124:'3477a0', 162:'6397b8', 203:'b4bdce', 255:'f6deca'})
    cloud = palette(diffuse, {0:'060a14', 23:'0c1427', 51:'192843', 82:'293961',
                              119:'445584', 152:'767ea8', 186:'b6aec7', 215:'f3c4b8', 255:'fff3dd'})
    # Exposed sea between steam banks and the small opening at frame left.
    gap = smooth(1720, 1990, x)*(1-smooth(3100, 3550, x)) + (1-smooth(110, 340, x))
    clear = gap*smooth(960, 1250, y)*(1-smooth(1550, 1620, y))
    vapor = .33 + .59*smooth(25, 152, red-blue) + .43*smooth(380, 1150, y)*(1-gap)
    vapor = np.clip(vapor, 0, 1)*(1-clear*.90)
    vapor = np.maximum(vapor, smooth(1480, 1670, y))
    ambient = mix(air, cloud, vapor)
    # Let the focus stay on the launch, not the sunset beyond the smoke.
    shade = .65 + .13*gap - .20*altitude - .13*smooth(3550, 4900, x)
    ambient *= shade[..., None]
    ambient *= 1-smooth(1000, 1720, y)[..., None]*np.array([.31, .19, .08], 'f')
    rim = smooth(80, 203, light)*np.exp(-((x-3770)/1060)**2-((y-805)/485)**2)
    ambient += rim[..., None]*np.array([.11, .032, .022], 'f')
    # Low, peach-coloured afterglow. Keep the tower and distant cloud shadows.
    haze = gap * np.exp(-((y-1625)/97)**2) * smooth(84, 146, light)*(1-smooth(1595, 1640, y))
    ambient = mix(ambient, np.array([.83, .285, .145], 'f'), .73*haze)
    return ambient


def hardware(ambient, light, day):
    # Transfer only the frost texture, never the daylight sky or its outline.
    box = np.s_[970:1350, 2450:2560]
    u, v = x[:, box[1]], y[box[0]]
    frost = day[box] - cv.GaussianBlur(day[box], (0, 0), 2.8)
    center = 2514 - .037*(v-980)
    body = (1-smooth(18, 28, abs(u-center)))*smooth(980, 993, v)*(1-smooth(1328, 1345, v))
    metal = palette(light[box]+.63*frost, {0:'030917', 56:'17294b', 134:'4e6486',
                                           197:'898ca5', 255:'e9c8b3'})
    ambient[box] = mix(ambient[box], metal, body)
    # Keep the tower's open lattice silhouetted, lighting only its warm struts.
    tower = (1-smooth(97, 130, abs(x-2492)))*smooth(1380, 1430, y)*(1-smooth(1660, 1860, y))
    ambient *= (1-.32*tower*(1-smooth(54, 105, light)))[..., None]


def water(ambient, light, day):
    # The daylight plate resolves the dark islands inside the specular streak.
    wet = smooth(2170, 2390, y)*smooth(17, 47, day)*smooth(12, 49, light)
    glint = np.exp(-((x-2480)/(110+.17*(y-2170).clip(0)))**2)
    reflection = .82*glint + .18*np.exp(-((x-2480)/810)**2)
    ambient += (wet*(1-reflection)*smooth(24, 126, light))[..., None]*np.array([.005, .029, .054], 'f')
    strength = wet*reflection*(.025+1.70*(light/156)**2.5)
    ambient *= (1-.82*reflection*wet)[..., None]
    ambient += strength[..., None]*np.array([1., .29, .065], 'f')


def ignition(ambient, light, blue, day):
    # Inside the exhaust, recover structure from the less exposed plate and
    # the sunset's blue channel. The green and red channels are near white.
    axis = 2506-.044*(y-1350)
    jet = (1-smooth(31, 73, abs(x-axis)))*smooth(1338, 1350, y)*(1-smooth(1820, 2020, y))
    core = jet*smooth(190, 218, light+96*smooth(1525, 1690, y))
    detail = .55*blue + .45*day
    flame = palette(detail, {0:'c45c2b', 104:'ff8d38', 148:'ffb352', 185:'ffd095',
                             211:'ffe6bd', 237:'fff5e3', 255:'fffffa'})
    flame *= np.array([1.65, 1.13, 1.0], 'f')
    # A short, intense pool at the pad and softer light through nearby steam.
    pool = np.exp(-((x-2480)/802)**2-((y-2010)/249)**2)
    # The dark strip of coast behind the launch tower is not steam.
    coast = .78*(1-smooth(1730, 1910, y))*(1-smooth(126, 181, light))
    smoke = smooth(32, 132, light)*(1-smooth(2180, 2330, y))*(1-coast)
    hot = smooth(105, 235, light)*pool*smoke
    emission = np.maximum(core, hot)
    near = scatter(emission, 2, 13)
    far = scatter(emission, 12, 125)
    heat = np.clip(pool*smoke + far*.23*smoke, 0, 1)
    ember = palette(light, {0:'100819', 36:'342032', 68:'7e3541', 103:'cd5640',
                            145:'ff963f', 180:'ffca70', 210:'ffdd9c', 255:'fff8d8'})
    ember *= np.array([1.33, 1.04, .97], 'f')
    out = mix(ambient, ember, heat**1.85)
    out = mix(out, flame, core)
    bounce = (1-emission)*(.19*near + .16*far*smoke + .003*pool)
    out += bounce[..., None]*np.array([1, .42, .12], 'f')
    return out


def encode(rgb):
    # Smooth shoulder above 80% linear white, then the standard sRGB transfer.
    excess = np.maximum(rgb-.8, 0)
    rgb = np.minimum(rgb, .8) + .2*excess/(.2+excess)
    return np.where(rgb <= .0031308, 12.92*rgb, 1.055*rgb**(1/2.4)-.055)


def dither():
    # Suppress low frequencies then rank to restore uniform thresholds.
    a = np.random.default_rng(42).standard_normal((512, 512), dtype='f')
    f = np.fft.fftfreq(512)
    radius = np.hypot(f[:, None], f)
    a = np.fft.ifft2(np.fft.fft2(a)*smooth(.08, .45, radius)).real
    tile = (a.ravel().argsort().argsort().reshape(a.shape).astype('f')+.5)/a.size
    return np.tile(tile, (6, 10))[:2880]


def load(path):
    with Image.open(path) as image:
        if image.size != SIZE:
            raise ValueError(f'Expected the 5120 × 2880 original: {path}')
        return np.asarray(image.convert('RGB'), dtype='f')


DAYTIME_STUDIES = {'morning': 'Morning-Skylight-01', 'golden-hour': 'Golden-Hour-Amber-01'}
BLUE_HOUR_STUDIES = {'blue-hour': 'Twilight-BlueHour-02', 'blue-hour-03': 'Twilight-BlueHour-03'}
MIDNIGHT_STUDIES = {'midnight': 'Midnight-Silver-01', 'pearl': 'Midnight-Pearl-02'}
EXHAUST = '100f21 29263a 63444b 9e6346 de8549 fdac61 fdda92 feedbd fffff1'

# Paired sRGB ramps: skylight and warm light reflected by steam and water.
LOOKS = {
    'slate': (
        '070a10 0f1824 192739 203248 324c69 537197 8da8c0 e2dccc fff6e2',
        '080b11 20242a 423f3e 795d47 a47e60 cba784 f6b777 ffe4b9 fffef5',
    ),
    'iris': (
        '070820 161331 1d1e4b 252966 324490 506cc2 9996ee f3b7dc fff2de',
        '090721 272047 533266 8d487b cb4e86 fd8291 fdb073 fddfa6 fffdf2',
    ),
    'twilight': (
        '060d25 0d1b40 152851 213c72 3964a6 719ed4 b3d6fa e9f7ff fffffe',
        '150d28 412145 994367 de4a60 fb6a5e fd995e fed38e ffebbb fffff1',
    ),
    'moonlit': (
        '040b1e 0b193e 10295c 20447a 3769a4 67a8d7 b3e1fc e4f5ff fffbfa',
        '100e21 302944 734450 c76446 f79051 ffaf63 ffd68d ffebbd fffff1',
    ),
    'midnight': (
        '050d22 0a1736 112651 1a3766 295989 5094bd bde4f6 effbff fffeff',
        EXHAUST,
    ),
    'pearl': (
        '050d22 0a1736 112651 1e3866 395888 758fb2 e0dfd9 fff8eb fffeff',
        EXHAUST,
    ),
}


def day_ramp(value, colors):
    levels = [0, 24, 52, 80, 110, 142, 176, 213, 255]
    return grade(value, dict(zip(levels, map(bytes.fromhex, colors.split()), strict=True)))


def dawn(rgb, daylight, day, light, sunset_warmth):
    red, _, blue = daylight.transpose(2, 0, 1)
    base = rgb*255
    v = cv.cvtColor(base, cv.COLOR_RGB2GRAY)
    high = 1-smooth(250, 1500, y)
    sky = smooth(-6, 70, blue-red)*high
    glow = np.exp(-((x-2930)/1330)**2-((y-1530)/360)**2)
    horizon = np.exp(-((y-1550)/410)**2)
    wet = smooth(2170, 2400, y)*smooth(16, 110, light)
    value = .48*day+.32*light+.20*v
    value *= 1-.42*high-.11*smooth(1550, 1960, y)
    value += 24*glow*smooth(55, 152, day)+21*wet

    cool = day_ramp(value, '050c1b 182637 344660 495e79 617997 8699ae b2c1cb d7dce5 fff8ed')
    air = day_ramp(value, '07112a 112143 224372 4274aa 7ca3ce 8ebdd6 c6dce5 e1e8e9 fff8ed')
    warm = day_ramp(value, '160f26 312339 624858 8f5a60 c37968 e4917d f9bb90 fee8bc fff7ec')
    lit = smooth(-16, 65, red-blue)*smooth(65, 182, day)
    edge = smooth(142, 205, day)*smooth(50, 180, sunset_warmth)
    weight = .35*lit+.29*edge+(.68*glow+.39*horizon)*smooth(60, 143, day)
    out = mix(mix(cool, air, sky), warm, np.minimum(weight, 1))
    out = .86*mix(out, warm, .54*wet)+.14*daylight

    # Keep the morning haze over open water, behind the smoke.
    gap = smooth(1720, 2130, x)*(1-smooth(2980, 3520, x)) + (1-smooth(90, 370, x))
    mist = gap*np.exp(-((y-1590)/188)**2)*smooth(32, 90, day)
    out = mix(out, np.array([254, 200, 154], 'f'), (.16+.27*glow)*mist)
    pool = np.exp(-((x-2480)/810)**2-((y-1940)/390)**2)
    heat = np.maximum(smooth(66, 162, v)*pool, smooth(151, 218, v)*smooth(1300, 1360, y))
    heat = np.maximum(heat, .52*wet*np.exp(-((x-2500)/490)**2))
    return mix(out, base, heat)/255


def align_clouds(day, light, sunset_warmth, v):
    # The upper-right clouds have different outlines. Transfer their side light
    # along daylight edges instead of superimposing the second silhouette.
    patch = np.s_[160:1130, 3470:4820]
    u, row = x[:, patch[1]], y[patch[0]]
    mask = smooth(3470, 3710, u)*(1-smooth(4610, 4820, u))
    mask = mask*smooth(160, 320, row)*(1-smooth(970, 1130, row))
    guide = day[patch]

    def mean(a):
        return cv.blur(a, (103, 103))

    center = mean(guide)
    variance = mean(guide*guide)-center*center
    mask *= smooth(90, 420, variance)
    for channel in (light, sunset_warmth, v):
        original = channel[patch]
        level = mean(original)
        slope = (mean(original*guide)-level*center)/(variance+64)
        aligned = mean(slope)*guide+mean(level-slope*center)
        original += mask*(aligned-original)


def daytime(rgb, daylight, day, light, sunset_warmth, style):
    red, _, blue = daylight.transpose(2, 0, 1)
    base = rgb*255
    v = cv.cvtColor(base, cv.COLOR_RGB2GRAY)
    align_clouds(day, light, sunset_warmth, v)
    if style == 'morning':
        # Soft white light on the steam, with a trace of dawn over the sea.
        sky = smooth(9, 85, blue-red)*(1-smooth(720, 1380, y))
        wet = smooth(2250, 2440, y)*smooth(25, 115, light)
        value = .75*day+.12*light+.13*v
        value += .02*day*(1-smooth(155, 222, day))+8*wet
        cool = day_ramp(value, '080f1c 1a2734 314360 475e7c 637c98 91a7be c2d0db e4e8e8 fbf9f1')
        air = day_ramp(value, '071938 0f3960 1e5187 246aa4 378bc4 70b3de b2d7ea e1eff5 fefefe')
        warm = day_ramp(value, '140e19 2f2a28 55423a 826358 ac856e dca982 f6d2ab fcebd0 fff9e7')
        lit = smooth(-9, 67, red-blue)*smooth(72, 196, day)
        edge = smooth(124, 210, day)*smooth(24, 164, sunset_warmth)
        weight = .34*lit+.34*edge+.22*smooth(22, 104, red-blue)*smooth(550, 1700, y)
        out = mix(mix(cool, air, sky), warm, np.minimum(weight, 1))
        low = np.exp(-((y-1530)/320)**2)*smooth(63, 154, day)
        out = mix(.72*out+.28*daylight, np.array([254, 228, 188], 'f'), .26*low)
        out = mix(out, air, .36*wet)
        out = mix(out, warm, .36*wet*np.exp(-((x-2500)/710)**2))
        ground, strength, bounce = [1.06, 1.24, .98], .71, .74
    else:
        # Afternoon light strikes the seaward rims and reflects in the right-hand pools.
        sky = smooth(12, 86, blue-red)*(1-smooth(730, 1550, y))
        wet = smooth(2180, 2420, y)*smooth(20, 118, light)
        side = .55+.45*smooth(1020, 4320, x)
        rim = smooth(12, 150, sunset_warmth)*smooth(73, 180, light)
        lit = smooth(-6, 82, red-blue)*smooth(62, 172, day)
        glow = np.exp(-((y-1420)/540)**2)*smooth(91, 166, day)
        value = .49*day+.42*light+.09*v
        value *= .90+.10*smooth(54, 194, day)-.23*sky
        value += 23*side*rim*(1-smooth(168, 238, day))+14*wet
        cool = day_ramp(value, '080e1a 171f33 34405a 505e78 677c98 98a9ba c5cacc e4e4df fffaf4')
        air = day_ramp(value, '0e1632 172b4c 1a4274 235d96 397db5 91abc1 bfd5e5 ede9e7 ffffff')
        warm = day_ramp(value, '160f17 2c1f22 57403c 975036 be6732 e88d45 fbb560 fddc8f fdf7d4')
        weight = .54*lit+.46*rim*side+.77*glow*side
        out = mix(mix(cool, air, sky), warm, np.minimum(weight, 1))
        out = mix(out, air, .68*wet*(1-side))
        out = .75*mix(out, warm, wet*side**1.5)+.25*daylight
        out = mix(out, warm, .19*smooth(1410, 1590, y)*smooth(40, 115, day))
        ground, strength, bounce = [1.13, 1.12, .89], .65, 1

    # Texture separates rough islands from equally dark, smooth reflections.
    small = cv.resize(day, (1120, 630), interpolation=cv.INTER_AREA)
    grain = abs(small-cv.GaussianBlur(small, (0, 0), 2))
    rough = cv.resize(smooth(1, 4, cv.GaussianBlur(grain, (0, 0), 3)), SIZE)
    flats = smooth(2370, 2460, y)*rough*(1-smooth(24, 69, light))*smooth(3, 32, red-blue)
    out = mix(out, daylight*np.array(ground, 'f'), strength*flats)
    pool = np.exp(-((x-2480)/810)**2-((y-1940)/390)**2)
    heat = np.maximum(smooth(72, 169, v)*pool*bounce, smooth(153, 217, v)*smooth(1300, 1360, y))
    heat = np.maximum(heat, .54*wet*np.exp(-((x-2500)/500)**2))
    return mix(out, base, heat)/255


def blue_hour(rgb, light, reference, style):
    # Relight the foreground from both originals, keeping the old dusk sky.
    v = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)*255
    fill = smooth(5, 42, light)*(1-smooth(24, 163, v))
    level = v+(14+.14*light)*fill
    level *= 1-.37*(1-smooth(780, 1560, y))
    level += .155*light*(1-smooth(142, 203, v))
    level += 16*smooth(1500, 2350, y)*(1-smooth(36, 111, level))

    old = cv.cvtColor(reference, cv.COLOR_RGB2GRAY)
    strength = .54-.30*smooth(1000, 1920, y)
    horizon = np.exp(-((y-1540)/195)**2)*smooth(30, 95, old)
    strength = strength+(1-strength)*.93*horizon
    # Use the registered outlines, not the old halos around the hull and tower.
    metal = (1-smooth(95, 155, abs(x-2500)))*smooth(540, 690, y)*(1-smooth(1500, 1770, y))
    delta = (old-level)*strength
    if style == 'blue-hour-03':
        # Follow the angled hull. Match sky through the tower to the sky either side.
        hull = 1-smooth(24, 35, abs(x-(2515-.036*(y-980))))
        metal *= np.maximum(hull, smooth(1360, 1410, y))
        left = delta[:, 2320:2350].mean(axis=1, keepdims=True)
        right = delta[:, 2650:2680].mean(axis=1, keepdims=True)
        sky = left+(right-left)*smooth(2335, 2665, x)
        level += metal*sky*smooth(55, 134, light)*smooth(1320, 1360, y)
    level += delta*(1-metal)
    level += 14*smooth(20, 88, old)*(1-smooth(135, 194, old))*(1-.93*horizon)

    tint = cv.GaussianBlur(reference-old[..., None], (0, 0), 2.5)
    # Follow the sunset silhouette where the reference's orange fringe floats in the sky.
    patch = np.s_[700:1070, 3690:3970]
    u, row = x[:, patch[1]], y[patch[0]]
    sky = smooth(100, 146, light[patch])
    sky *= smooth(3690, 3760, u)*(1-smooth(3870, 3970, u))
    sky *= smooth(700, 770, row)*(1-smooth(990, 1070, row))
    nearby = tint[700:1070, 3710:3740].mean(axis=1, keepdims=True)
    tint[patch] = mix(tint[patch], nearby, cv.GaussianBlur(sky, (0, 0), 3))

    # Reduce chroma only where it would clip.
    scale = np.minimum(1, (253-level)/np.maximum(1, tint.max(axis=2)))
    scale = np.minimum(scale, (level-2)/np.maximum(1, -tint.min(axis=2)))
    graded = level[..., None]+tint*scale.clip(0, 1)[..., None]
    return mix(graded/255, rgb, smooth(106, 202, v)*smooth(1250, 1360, y))


def twilight(value, light, sunset_warmth, heat):
    # Let the sky deepen before the sunlit edges of the high clouds fade.
    fill = smooth(6, 43, light)
    value += (9+.14*light)*fill*(1-smooth(24, 150, value))
    value *= 1-.35*(1-smooth(560, 1510, y))
    rim = smooth(-48, 181, sunset_warmth)*smooth(30, 190, light)
    value += 44*rim*(1-smooth(920, 1430, y))

    # Confine the afterglow to open sky, then pick up its colour in the water.
    gap = smooth(1600, 2080, x)*(1-smooth(3080, 3680, x)) + (1-smooth(125, 376, x))
    horizon = gap*np.exp(-((y-1570)/345)**2)*smooth(75, 141, light)
    warm = np.maximum(rim*(1-.19*smooth(930, 1920, y)), horizon)
    warm = np.maximum(warm, smooth(-18, 83, heat)*smooth(1530, 1860, y))
    warm = np.maximum(warm, .83*smooth(2180, 2400, y)*smooth(29, 136, light))
    warm += (1-warm)*.20*smooth(-72, 131, sunset_warmth)*smooth(22, 75, light)
    return value, warm


def moonlight(value, warm, light, sunset_warmth):
    # Lift the steam and tidal flats without washing out the upper sky.
    fill = smooth(200, 1500, y)*smooth(6, 32, light)
    value += fill*(1-smooth(24, 136, value))*(13 + .15*light)
    pool = np.exp(-((x-2480)/1210)**2-((y-1950)/340)**2)
    value += pool*smooth(22, 126, light)*(1-smooth(115, 192, value))*16
    value *= 1-.34*(1-smooth(1210, 1750, y))*(1-smooth(151, 218, value))
    moon = np.exp(-((x-4100)/1350)**2-((y-700)/1200)**2)
    value += 58*moon*smooth(69, 187, light)*(1-smooth(129, 188, value))

    # Keep gold on the lower smoke and reflections, not across the horizon.
    warm = np.maximum(warm*smooth(1460, 1860, y), pool*smooth(30, 95, light))
    lower = smooth(1150, 1690, y)*(1-smooth(2110, 2530, y))
    warm += (1-warm)*smooth(75, 182, sunset_warmth)*lower*.42
    horizon = np.exp(-((x-2480)/736)**4-((y-1470)/209)**2)
    warm *= 1-.83*horizon*(1-smooth(145, 215, value))
    return value, warm


def midnight(value, light, heat, style):
    # Soft fill from the sky, with the brightest silver in breaks in the clouds.
    fill = smooth(240, 1650, y)*smooth(6, 32, light)
    value += fill*(1-smooth(24, 136, value))*(15 + .14*light)
    value *= 1-.39*(1-smooth(1370, 1950, y))*(1-smooth(148, 214, value))
    gleam = np.exp(-((x-3810)/1250)**2-((y-680)/870)**2)
    value += (7+71*gleam)*smooth(99, 194, light)*(1-smooth(144, 196, value))
    value += smooth(2180, 2410, y)*smooth(32, 132, light)*(12+32*np.exp(-((x-3850)/698)**2))

    # Subdue the sunset band without losing the distant coastline.
    gap = smooth(1660, 2100, x)*(1-smooth(3010, 3570, x)) + (1-smooth(110, 340, x))
    dusk = np.exp(-((y-1575)/320)**2)*gap
    value *= 1-.38*dusk*(1-smooth(145, 210, value))
    value += 12*gap*smooth(1590, 1660, y)*(1-smooth(1720, 1870, y))*smooth(17, 74, light)

    # The only warm source is the exhaust and its reflection.
    pad = np.exp(-((x-2490)/880)**2-((y-1990)/305)**2)
    wet = smooth(2120, 2370, y)*np.exp(-((x-2480)/400)**2)
    warm = np.maximum(pad*smooth(44, 134, light), wet*smooth(-14, 88, heat))
    warm = np.maximum(warm, smooth(30, 106, heat)*smooth(1570, 1840, y))
    if style == 'pearl':
        # Return soft amber light to steam and tidal pools, not the horizon.
        bounce = smooth(1320, 1810, y)*smooth(34, 143, light)
        bounce *= 1-gap*(1-smooth(1600, 1850, y))
        reach = np.exp(-((x-2480)/1720)**2)
        warm += (1-warm)*bounce*(.24 + .44*reach)*(1-.33*smooth(2120, 2450, y))
    return value, warm


def color_grade(rgb, light, sunset_warmth, style):
    r, g, b = (rgb*255).transpose(2, 0, 1)
    value = .30*r + .59*g + .11*b
    # Recover lower-bank and shoreline texture from the sunset, not a flat lift.
    low = smooth(1420, 2300, y)*(1-smooth(21, 94, value))
    value += low*(light-12).clip(0, 61)*.17

    if style == 'twilight':
        value, warm = twilight(value, light, sunset_warmth, r-b)
    elif style in MIDNIGHT_STUDIES:
        value, warm = midnight(value, light, r-b, style)
    else:
        warm = smooth(-55, 55, r-b) + .24*smooth(25, 55, r-g)
        warm = np.minimum(warm, 1)*smooth(22, 75, value)
        reflected = .34*smooth(750, 1850, y) + .29*smooth(2200, 2400, y)
        warm = np.maximum(warm, smooth(18, 83, light)*smooth(15, 157, sunset_warmth)*reflected)
        rim = smooth(55, 188, sunset_warmth)*smooth(65, 155, value)
        warm += (1-warm)*rim*(.23 + .38*smooth(2500, 4400, x))*(1-smooth(940, 1480, y))

        if style == 'moonlit':
            value, warm = moonlight(value, warm, light, sunset_warmth)

    def tint(levels, colors):
        return grade(value, dict(zip(levels, map(bytes.fromhex, colors.split()), strict=True)))

    sky, glow = LOOKS[style]
    cool = tint([0, 12, 26, 46, 75, 110, 155, 198, 255], sky)
    lit = tint([0, 23, 50, 80, 115, 155, 192, 225, 255], glow)
    # Keep more of the original V2 colour in the exhaust highlights.
    return mix(mix(cool, lit, warm)/255, rgb, .16 + .78*smooth(172, 235, value))


def render(frames, style=None):
    sun = load(frames/'tokyo-night--0-liftoff.webp')
    register(sun)
    daylight = load(frames/'starship--1-starbase.webp')
    day = cv.cvtColor(daylight, cv.COLOR_RGB2GRAY)
    red, green, blue = sun.transpose(2, 0, 1)
    light = .32*red + .53*green + .15*blue
    ambient = atmosphere(light, red, blue)
    hardware(ambient, light, day)
    water(ambient, light, day)
    rgb = encode(ignition(ambient, light, blue, day))
    if style == 'dawn':
        return dawn(rgb, daylight, day, light, red-blue)
    if style in DAYTIME_STUDIES:
        return daytime(rgb, daylight, day, light, red-blue, style)
    if style in BLUE_HOUR_STUDIES:
        return blue_hour(rgb, light, load(frames/'Twilight-rebuilt.png'), style)
    return rgb if style is None else color_grade(rgb, light, red-blue, style)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames', type=Path, nargs='?', default=root/'frames')
    parser.add_argument('--style', choices=[*LOOKS, *BLUE_HOUR_STUDIES, 'dawn', *DAYTIME_STUDIES], help='Optional colour study; omit for original V2')
    args = parser.parse_args()
    rgb = render(args.frames, args.style)
    name = 'Nightfall-V2'
    if args.style in MIDNIGHT_STUDIES:
        name = MIDNIGHT_STUDIES[args.style]
    elif args.style in BLUE_HOUR_STUDIES:
        name = BLUE_HOUR_STUDIES[args.style]
    elif args.style in DAYTIME_STUDIES:
        name = DAYTIME_STUDIES[args.style]
    elif args.style == 'dawn':
        name = 'Dawn-Apricot-01'
    elif args.style == 'twilight':
        name = 'Twilight-Coral-01'
    elif args.style:
        name += f'-{args.style.title()}'
    assert np.isfinite(rgb).all() and 0 <= rgb.min() < rgb.max() < 1
    # Guard the dark hull and the bright but textured exhaust against clipping.
    jet = rgb[1470:1600, 2485:2515]
    assert rgb[820, 2515].mean() < rgb[820, 2440].mean() < jet.mean()
    assert jet[..., 2].std() > .03
    if args.style == 'twilight':
        # The graded frame should sit between Moonlit and the native sunset.
        assert 79 < cv.cvtColor(rgb, cv.COLOR_RGB2GRAY).mean()*255 < 90
    if args.style == 'dawn':
        assert rgb[1400:1530, 2750:3050, 0].mean() > rgb[:340, :1500, 0].mean()
    if args.style in ('blue-hour-03', 'dawn', *DAYTIME_STUDIES):
        # No bright vertical band between the exhaust and the open sky.
        sky = cv.cvtColor(rgb[1370:1410], cv.COLOR_RGB2GRAY)
        assert abs(sky[:, 2550:2590].mean()-sky[:, 2660:2720].mean())*255 < 5
    if args.style in (*MIDNIGHT_STUDIES, *BLUE_HOUR_STUDIES, 'dawn', *DAYTIME_STUDIES):
        assert rgb.max()*255 <= 254 and rgb[2250:].mean()*255 > 50
    previews = root/'previews'
    previews.mkdir(exist_ok=True)
    master = previews/f'{name}-16bit.png'
    if not cv.imwrite(str(master), np.rint(rgb[..., ::-1]*65535).astype('uint16')):
        raise OSError(master)
    # The same blue-noise threshold in all channels avoids coloured speckles.
    out = Image.fromarray(np.minimum(255*rgb+dither()[..., None], 255).astype('uint8'))
    out.save(previews/f'{name}-5K.png', compress_level=3)
    out.resize((1600, 900), Image.Resampling.LANCZOS).save(previews/f'{name}.png')
