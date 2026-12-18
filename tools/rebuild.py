# uv run --with opencv-python-headless --with pillow python tools/rebuild.py [Twilight]
import argparse
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
previews = root / 'previews'
previews.mkdir(exist_ok=True)

def load(name):
    return np.asarray(Image.open(root / 'frames' / name).convert('RGB'))

def gray(rgb):
    return cv.cvtColor(rgb, cv.COLOR_RGB2GRAY).astype('f')

def blur(a, sigma):
    return cv.GaussianBlur(a, (0, 0), sigma)

def local_contrast(rgb):
    y = gray(rgb)
    detail = y - blur(y, 7)
    return np.clip(128 + 44*detail/np.sqrt(blur(detail**2, 7)+64), 0, 255).astype('uint8')

parser = argparse.ArgumentParser()
parser.add_argument('scene', nargs='?', default='Morning', choices=['Dawn','Morning','Golden-Hour','Twilight','Nightfall','Midnight'])
scene = parser.parse_args().scene
base = load('starship--1-starbase.webp')
source = Image.open(root / 'sources' / f'{scene}.png').convert('RGB')
ai = np.asarray(source)
assert base.shape == (2880, 5120, 3)
h,w = ai.shape[:2]
def relight(base):
    small = cv.resize(base, (w,h), interpolation=cv.INTER_AREA)
    a,b = map(local_contrast, (small, ai))
    # Only warp the reference; limit motion where the cloud patterns differ.
    flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(a,b,None)
    grid = np.indices((h,w), dtype='f')[::-1].transpose(1,2,0)
    coords = grid + blur(np.clip(flow,-10,10), 3)
    ref = cv.remap(ai, coords, None, cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT).astype('f')
    error = np.abs(a.astype('f')-b).mean()
    aligned = np.abs(a.astype('f')-cv.remap(b,coords,None,cv.INTER_LINEAR)).mean()
    print(f'Local contrast MAE: {error:.2f} -> {aligned:.2f}')
    assert aligned < error

    # Estimate a locally varying contrast slope and RGB offset at reference scale.
    y = gray(small)
    z = gray(ref)
    my,mz = blur(y,5),blur(z,5)
    var = np.maximum(blur(y*y,5)-my*my,0)
    cov = blur(y*z,5)-my*mz
    slope = blur(np.clip((cov+100)/(var+100),.55,1.65),3)
    # In dark areas, daylight contrast can produce black outlines and bright halos.
    if scene in ('Twilight','Nightfall','Midnight','Dawn'):
        gain = np.clip((mz+8)/(my+8), .12, 1)
        slope = blur(np.minimum(slope, 1.65*gain),3)
    residual = ref-small*slope[:,:,None]
    offset = blur(residual,2.4)
    # Preserve fine painted wisps in open sky, not a second set of tower edges.
    sky = np.clip((small[:,:,2].astype('f')-small[:,:,0]-28)/65,0,1)
    offset += (blur(sky,5)*.8)[:,:,None]*(blur(residual,.65)-offset)
    size = (5120,2880)
    return base*cv.resize(slope,size)[:,:,None] + cv.resize(offset,size,interpolation=cv.INTER_CUBIC)

rgb = relight(base)
# The sunset plate resolves the steam better. Borrow only its luminance detail.
sunset = relight(load('tokyo-night--0-liftoff.webp'))
rows,cols = np.ogrid[:2880,:5120]
side = np.clip((abs(cols-2500)-160)/180,0,1)
upper = np.clip((1960-rows)/220,0,1)
mask = (upper*np.maximum(side,np.clip((700-rows)/140,0,1))).astype('f')
delta = gray(sunset)-gray(rgb)
rgb += (mask*(delta-.5*blur(delta,12)))[:,:,None]
assert np.isfinite(rgb).all()
out = np.clip(rgb+.5,0,255).astype('uint8')
Image.fromarray(out).save(root/'frames'/f'{scene}-rebuilt.png',compress_level=3)
Image.fromarray(out).resize((1280,720),Image.Resampling.LANCZOS).save(previews/f'{scene}-rebuilt-preview.jpg',quality=96)

# One pixel per output pixel; show the smaller AI crop at native size, centered.
baseline = previews / f'{scene}-5K.webp'
up = np.asarray(Image.open(baseline).convert('RGB') if baseline.exists() else source.resize((5120,2880),Image.Resampling.LANCZOS))
font = ImageFont.load_default(size=24)
board = Image.new('RGB',(4*536,4*352+68),'#101824')
draw = ImageDraw.Draw(board)
labels = ['Daylight','AI','Upscaled','Rebuilt']
for i,(im,label) in enumerate(zip([base,ai,up,out],labels)):
    left = i*536+12
    draw.text((left,16),label+'   '+str(im.shape[1])+' × '+str(im.shape[0]),font=font,fill='#e2edfa')
    for j,(cx,cy) in enumerate([(2516,849),(2452,1570),(1125,1275),(1830,2500)]):
        x,y = round(cx*im.shape[1]/5120),round(cy*im.shape[0]/2880)
        dx,dy = round(256*im.shape[1]/5120),round(164*im.shape[0]/2880)
        patch = im[y-dy:y+dy,x-dx:x+dx]
        board.paste(Image.fromarray(patch),(left+256-dx,68+j*352+164-dy))
board.save(previews/f'{scene}-comparison.png')
