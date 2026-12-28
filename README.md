# Omarchy Dynamic Wallpaper

Four wallpapers for Omarchy that follow your local clock from dawn to midnight. They are not looping videos.

| Wallpaper | What changes | Images |
| --- | --- | --- |
| **Glowing City** | A hillside neighbourhood in summer, from morning mist to jade city lights | 4K, 9.6 MiB download |
| **Liftoff** | One rocket launch in eight kinds of light | 5K, 87 MiB download |
| **City Window** | Sunlight and shadows turn across the room; the city lights up at night | 4K, 6 MiB, built locally |
| **Winding Road** | Misty dawn, green noon, magenta sunset, light trails after dark | 5K, 60 MiB, built locally |

| Glowing City | City Window |
| --- | --- |
| [![Glowing City at eight times of day](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/glowing-city.jpg)](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/glowing-city.jpg) | [![City Window at eight times of day](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/city-window.jpg)](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/city-window.jpg) |
| [32-second preview](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/glowing-city-preview.mp4) | [24-second preview](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/city-window-preview.mp4) |

| Liftoff | Winding Road |
| --- | --- |
| [![Liftoff at eight times of day](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff.jpg)](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff.jpg) | [![Winding Road at eight times of day](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.3.0/winding-road.jpg)](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.3.0/winding-road.jpg) |
| [30-second preview](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff-preview.mp4) | [24-second preview](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.3.0/winding-road-preview.mp4) |

This unofficial extension uses Qt Quick to blend two images on the GPU, and updates the blend every 30 seconds. Selecting another wallpaper unloads the component. There is no separate daemon, and Python is only needed to build images.

## Install

**Experimental.** Tested on Omarchy 4.6.3 with GPU-backed Qt Quick. Requires Git and patch; Glowing City and Liftoff also need curl, GNU tar and zstd. City Window and Winding Road need [uv](https://docs.astral.sh/uv/). The patch changes a user-owned clone of the background plugin, not the system files. If you already have a custom background plugin, review the patch manually instead.

Use Bash and stop if any step fails. Keep the cloned folder in place: the plugin reads the images through symlinks.

1. Get the code and check compatibility **before** cloning the plugin. Stop if the patch fails.

   ```bash
   git clone --branch v0.4.0 https://github.com/zhudatou630/omarchy-dynamic-wallpaper.git
   cd omarchy-dynamic-wallpaper
   patch --dry-run --fuzz=0 -o /dev/null /usr/share/omarchy/shell/plugins/background/Background.qml < Background.patch
   ```

2. Get the images for the wallpapers you want, and link them. Do not overwrite an existing link.

   ```bash
   data="$HOME/.local/share/omarchy-dynamic-wallpaper"
   theme=$(<"$HOME/.local/state/omarchy/current/theme.name")
   covers="$HOME/.config/omarchy/backgrounds/$theme"
   mkdir -p "$data" "$covers"
   ```

   Glowing City (ready to use, no source image or AI tools required):

   ```bash
   curl -fLO https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.4.0/glowing-city-4k.tar.zst &&
     echo 'bd68ded0d44715e612c44fd7e804efc1b4ab7f4ca785259ca703a9bad63f8437  glowing-city-4k.tar.zst' | sha256sum -c - &&
     tar --zstd --keep-old-files -xf glowing-city-4k.tar.zst jade &&
     ln -sT "$PWD/jade" "$data/jade" && cp -n jade/Sunset.webp "$covers/Glowing-City-Dynamic.webp"
   ```

   Liftoff:

   ```bash
   curl -fLO https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff-5k.tar.zst
   echo 'c34959811bbe0a2b56207f33c443ee74824fc54091fa9d0568415e8f8c37dbda  liftoff-5k.tar.zst' | sha256sum -c - &&
     tar --zstd -xf liftoff-5k.tar.zst --strip-components=1 liftoff/frames liftoff/Liftoff-Dynamic.webp &&
     ln -sT "$PWD/frames" "$data/frames" && cp -n Liftoff-Dynamic.webp "$covers/"
   ```

   City Window, from the stock Nord wallpaper:

   ```bash
   uv run --no-project --with-requirements requirements.txt python tools/city.py &&
     ln -sT "$PWD/city" "$data/city" && cp -n city/Sunset.webp "$covers/City-Window-Dynamic.webp"
   ```

   Winding Road, from the stock Tokyo Night wallpaper:

   ```bash
   uv run --no-project --with-requirements requirements.txt python tools/road.py &&
     ln -sT "$PWD/road" "$data/road" && cp -n road/Twilight.webp "$covers/Winding-Road-Dynamic.webp"
   ```

3. Clone the stock plugin once and patch the clone. Cloning immediately switches the running background service. Restarting the shell briefly reloads desktop components. The bundled shaders were built with Qt 6.12.1.

   ```bash
   plugin="$HOME/.config/omarchy/plugins/$USER.background"
   omarchy plugin clone omarchy.background &&
     cp qml/{Daylight,City,Road}.qml qml/{light,city}.frag.qsb "$plugin/" &&
     patch --fuzz=0 "$plugin/Background.qml" < Background.patch &&
     omarchy plugin validate "$plugin" && omarchy restart shell
   ```

4. Pick **Glowing City Dynamic**, **Liftoff Dynamic**, **City Window Dynamic** or **Winding Road Dynamic** in the wallpaper picker. The plugin recognises a cover by the end of its file name. You can put a prefix in front to change the order, such as `1-Liftoff-Dynamic.webp`, but keep the rest. The cover is also the fallback if an image fails to load.

**Rollback:** select a normal wallpaper, then run `omarchy plugin disable "$USER.background"` to restore the stock service. Clones do not automatically inherit upstream changes. Recheck the patch after Omarchy upgrades; do not apply it twice to the same file.

## Upgrade an existing install

In a clean clone, run `git fetch --tags && git switch --detach v0.4.0`. Repeat the setup at the start of step 2 and follow only the image instructions for wallpapers you are adding. For Glowing City, update the plugin below even if you already have Winding Road.

**City Window from v0.3.0:** the new frames remove the reading light glow. To refresh them, run the City Window build command from step 2 without the `ln` or `cp` commands, in the checkout your `$data/city` link points to. Refresh the picker cover too if you use it (preserve any numeric prefix). Switch away and back to reload. No plugin update is required for this change alone.

To update the plugin, back up your clone first. These commands start from the stock `Background.qml` and overwrite local edits:

```bash
plugin="$HOME/.config/omarchy/plugins/$USER.background"
cp /usr/share/omarchy/shell/plugins/background/Background.qml "$plugin/" &&
  cp qml/{Daylight,City,Road}.qml qml/{light,city}.frag.qsb "$plugin/" &&
  patch --fuzz=0 "$plugin/Background.qml" < Background.patch &&
  omarchy plugin validate "$plugin" && omarchy restart shell
```

If your Liftoff images are still from v0.1.0, run `bash tools/update.sh` too. It verifies the download, swaps all eight frames together, keeps the old ones under `archive/`, and prints the command to undo it. Switch away from Liftoff and back to reload.

## How the wallpapers work

**Glowing City** uses one AI-assisted repaint of Osaka Jade’s original night scene. All eight 3840 × 2160 images share the same upscaled painting. Masks change the sky, distant haze, buildings and individual windows without moving the outlines. Nightfall brings back the jade glow. The desktop uses Winding Road’s clock and shader; the 32-second video is an offline crossfade for preview only.

**City Window** is recoloured from Nord's City View. The window faces south: the sun rises on the left, passes above the frame and sets on the right. One sun position drives the glow on the horizon and the shadows of the window, the girl and her cat, computed live by a dedicated shader. Sunrise (06:24) and sunset (17:45) are fixed.

**Winding Road** is recoloured from Tokyo Night's wallpaper of that name. The view faces west, so sunset is the untouched original. It uses the same blend as Liftoff, with no shader of its own.

## Liftoff frames

For a custom set, use aligned 16:9 images and keep the following filenames in `frames/`.

| Local time | Image |
| --- | --- |
| 00:00–06:00 | Midnight-rebuilt.png |
| 07:00 | Dawn-rebuilt.png |
| 09:30 | Morning-rebuilt.png |
| 12:00 | starship--1-starbase.webp |
| 14:30 | Golden-Hour-rebuilt.png |
| 17:00 | tokyo-night--0-liftoff.webp |
| 19:30 | Twilight-rebuilt.png |
| 22:00 | Nightfall-rebuilt.png |

## Development

```sh
# Clock and sun tests: no display, GPU or artwork required
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input qml/tst_daylight.qml
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input qml/tst_city.qml
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input qml/tst_road.qml

# Rebuild after editing a shader (Qt Shader Tools)
/usr/lib/qt6/bin/qsb --glsl '100 es,120,150' -o qml/light.frag.qsb qml/light.frag
/usr/lib/qt6/bin/qsb --glsl '100 es,120,150' -o qml/city.frag.qsb qml/city.frag
```

The other Python tools are specific to the original 5K Liftoff workflow. `tools/rebuild.py` needs both original 5120 × 2880 WebP files in `frames/` and a matching reference in `sources/<scene>.png`. It overwrites the corresponding rebuilt frame. `tools/daylight.py` renders a still, or a 30-second FFmpeg preview when no time is supplied. The preview uses the same logarithmic blend as the shader, with the video frames resized before blending.

```sh
uv run --no-project --with-requirements requirements.txt python tools/rebuild.py Morning
uv run --no-project --with-requirements requirements.txt python tools/daylight.py 08:15
```

The CPU-only studies write to `previews/` without replacing the active frame. V1 uses only the sunset original. V2 also uses the daylight original and saves a 16-bit master alongside the 8-bit 5K image and thumbnail. Append `--style NAME` to the V2 command for a separately named study:

| Frame | Style | Output or lighting |
| --- | --- | --- |
| Dawn | `dawn` | `Dawn-Apricot-01` — cool shadows and soft apricot light over the water |
| Morning | `morning` | `Morning-Skylight-01` — soft white clouds and blue reflections |
| Golden Hour | `golden-hour` | `Golden-Hour-Amber-01` — amber side light and warm tidal pools |
| Twilight | `blue-hour-03` | `Twilight-BlueHour-03` — corrected sky lighting around the rocket |
| Twilight alternatives | `blue-hour`, `twilight` | `Twilight-BlueHour-02`, `Twilight-Coral-01` |
| Nightfall | `moonlit`, `slate`, `iris` | Moonlit clouds and warm reflections, blue-grey and gold, indigo and coral |
| Midnight | `pearl`, `midnight` | `Midnight-Pearl-02` (softer moonlight and warmer reflections), `Midnight-Silver-01` |

For either Blue Hour study, pass the **v0.1.0** frames directory as the input (e.g. `archive/before-v0.2.0.XXXXXXXX/frames` after an upgrade). The v0.2.0 `Twilight-rebuilt.png` is the output, not the original lighting reference.

```sh
frames=~/.local/share/omarchy-dynamic-wallpaper/frames
uv run --no-project --with-requirements requirements.txt python tools/nightfall.py "$frames"
uv run --no-project --with-requirements requirements.txt python tools/nightfall_v2.py "$frames"
```

See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream credits and terms.
