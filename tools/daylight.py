# uv run --with opencv-python-headless python tools/daylight.py [HH:MM]
import argparse
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import subprocess

import cv2 as cv
import numpy as np

root = Path(__file__).resolve().parents[1]
previews = root / 'previews'
previews.mkdir(exist_ok=True)
keys = [(360,'Midnight'), (420,'Dawn'), (570,'Morning'), (720,'Daylight'),
        (870,'Golden-Hour'), (1020,'Sunset'), (1170,'Twilight'),
        (1320,'Nightfall'), (1440,'Midnight')]
originals = {'Daylight':'starship--1-starbase.webp', 'Sunset':'tokyo-night--0-liftoff.webp'}

def interval(minute):
    if minute < 360:
        return 'Midnight', 'Midnight', 0.
    for (start,a),(end,b) in zip(keys,keys[1:]):
        if minute < end:
            t = (minute-start)/(end-start)
            return a,b,t*t*(3-2*t)
    return 'Midnight','Midnight',0.

assert interval(359)[0] == interval(1440)[0] == 'Midnight'
assert interval(495) == ('Dawn','Morning',.5)
assert all(interval(m)[0] == name and interval(m)[2] == 0 for m,name in keys)

parser = argparse.ArgumentParser(description='No argument: 30s preview. HH:MM: render one 5K still.')
parser.add_argument('time', nargs='?', type=lambda s: datetime.strptime(s,'%H:%M'))
time = parser.parse_args().time
size = (5120,2880) if time else (1920,1080)

def plate(name):
    path = root / 'frames' / originals.get(name, f'{name}-rebuilt.png')
    img = cv.imread(str(path))
    if img is None or img.shape != (2880,5120,3):
        raise ValueError(f'Expected 5K image: {path}')
    return cv.resize(img,size,interpolation=cv.INTER_AREA).astype('f')

# Keep the master geometry. A black pedestal limits amplification in deep shadows.
master = plate('Morning')
log_master = cv.log(master+18.)
sigma = 5*size[0]/5120

def smooth(field):
    return cv.GaussianBlur(field,(0,0),sigma)

@lru_cache(maxsize=2)
def lighting(name):
    if name == 'Morning':
        return np.zeros_like(master)
    ref = plate(name)
    gain = cv.log(ref+18.)-log_master
    # Retain more local lighting on the six already registered plates.
    if name in originals:
        return smooth(gain)
    return cv.addWeighted(smooth(gain),.65,gain,.35,0)

def render(minute):
    a,b,t = interval(minute)
    field = lighting(a)
    if t:
        field = cv.addWeighted(field,1-t,lighting(b),t,0)
    pixels = cv.exp(cv.add(log_master,field))
    return cv.addWeighted(pixels,1,pixels,0,-18,dtype=cv.CV_8U)

if time:
    output = previews / f'Liftoff-{time:%H%M}.png'
    if not cv.imwrite(str(output),render(time.hour*60+time.minute)):
        raise OSError(output)
else:
    output = previews/'Liftoff-30s.mp4'
    fps = 30
    # Four seconds per daytime transition, then two for dawn. Skip the overnight hold.
    timeline = [m for m,_ in keys[1:]]+[420]
    with subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24',
                           '-s','1920x1080','-r',str(fps),'-i','-','-c:v','libx264','-preset','veryfast',
                           '-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],
                          stdin=subprocess.PIPE) as encoder:
        for i,(start,end) in enumerate(zip(timeline,timeline[1:])):
            if end == 420:
                start = 360
            frames = fps*(2 if i==7 else 4)
            for j in range(frames):
                encoder.stdin.write(render(start+(end-start)*j/frames))
    if encoder.returncode:
        raise RuntimeError('ffmpeg failed')
print(output)
