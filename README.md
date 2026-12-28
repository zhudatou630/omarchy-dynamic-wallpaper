# Omarchy Dynamic Wallpaper

Liftoff follows a single rocket launch from dawn to midnight. The wallpaper changes with your local clock, not a looping video.

![Liftoff at eight times of day, from dawn to midnight](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff.jpg)

[30-second preview](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff-preview.mp4) · [5K wallpaper pack (87.1 MiB)](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff-5k.tar.zst) · [Release notes](https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/tag/v0.2.0)

This unofficial Omarchy extension uses Qt Quick to blend two images on the GPU. It updates the blend every 30 seconds. Selecting another wallpaper unloads the component. No separate daemon or Python runtime is needed on the desktop.

## Update from v0.1.0

For an unmodified v0.1.0 install, run this in Bash. No plugin patch or cover change is needed. The updater verifies the download, swaps all eight frames together (GNU mv with `--exchange`), and keeps your previous frames under `archive/`. It does not restart the shell or change your wallpaper selection.

```bash
cd -P "$HOME/.local/share/omarchy-dynamic-wallpaper/frames/.." &&
  git fetch origin tag v0.2.0 && git switch --detach v0.2.0 &&
  bash tools/update.sh
```

If Liftoff is already on screen, switch away and back to reload both textures. To roll back, run the swap command printed by the updater and reselect Liftoff.

## Install Liftoff

**Experimental.** Targets Omarchy 4.6.1 with GPU-backed Qt Quick. Requires Git, curl, GNU tar, zstd and patch. The patch changes a user-owned clone, not the system files. If you already have a custom background plugin, review the patch manually instead.

Use Bash and stop if any step fails. Download the eight 5120 × 2880 frames, a static cover and credits from the release:

```bash
git clone --branch v0.2.0 https://github.com/zhudatou630/omarchy-dynamic-wallpaper.git
cd omarchy-dynamic-wallpaper
curl -fL -o liftoff-5k.tar.zst https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/liftoff-5k.tar.zst
echo 'c34959811bbe0a2b56207f33c443ee74824fc54091fa9d0568415e8f8c37dbda  liftoff-5k.tar.zst' | sha256sum -c - &&
  tar --zstd -xf liftoff-5k.tar.zst --strip-components=1 liftoff/frames liftoff/Liftoff-Dynamic.webp
```

Keep this folder in place: the plugin reads the images through a symlink.

1. Check compatibility **before** cloning. Stop if the patch fails. The clone command immediately switches the running background service.

   ```sh
   patch --dry-run --fuzz=0 /usr/share/omarchy/shell/plugins/background/Background.qml < Background.patch
   ```

2. Link your frames and clone the stock plugin once. Do not overwrite an existing data directory or plugin.

   ```sh
   data="$HOME/.local/share/omarchy-dynamic-wallpaper"
   mkdir -p "$data"
   ln -sT "$PWD/frames" "$data/frames" && omarchy plugin clone omarchy.background
   ```

3. Update the clone. The bundled shader was built with Qt 6.12.1. Restarting the shell briefly reloads desktop components.

   ```sh
   plugin="$HOME/.config/omarchy/plugins/$USER.background"
   cp qml/{Daylight,City}.qml qml/{light,city}.frag.qsb "$plugin/" &&
     patch --fuzz=0 "$plugin/Background.qml" < Background.patch &&
     omarchy plugin validate "$plugin" && omarchy restart shell
   ```

4. Add the cover to your current theme, then select **Liftoff Dynamic** in the wallpaper picker. The cover is also the fallback if a frame fails to load.

   ```bash
   theme=$(<"$HOME/.local/state/omarchy/current/theme.name")
   covers="$HOME/.config/omarchy/backgrounds/$theme"
   mkdir -p "$covers" && cp -n Liftoff-Dynamic.webp "$covers/"
   ```

**Rollback:** select a normal wallpaper, then run `omarchy plugin disable "$USER.background"` to restore the stock service. Clones do not automatically inherit upstream changes. Recheck the patch after Omarchy upgrades; do not apply it twice to the same file.

## City Window

A second wallpaper, recoloured from Nord's City View. A girl reads by a south-facing window while the sun crosses it: its glow moves along the horizon, and the shadows of the window, the girl and her cat turn across the floor. Lamps and a reading light take over at night. The shadows are computed live, every 30 seconds, from one sun position. Sunrise (06:24) and sunset (17:45) are fixed.

The images are built locally from the stock wallpaper (about 6 MiB). It needs the files and patch from this revision, installed as in step 3; an older clone of the plugin must be patched again from the stock `Background.qml`. Then, in the clone of this repository:

```bash
uv run --no-project --with-requirements requirements.txt python tools/city.py
ln -sT "$PWD/city" "$HOME/.local/share/omarchy-dynamic-wallpaper/city"
```

Add a cover named `City-Window-Dynamic.webp` to your theme's backgrounds, as in step 4; any still will do, since it is only the thumbnail and the fallback.

## Frames

For a custom Liftoff set, use aligned 16:9 images and keep the following filenames in `frames/`.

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
# Clock tests: no display, GPU or artwork required
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input qml/tst_daylight.qml

QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input qml/tst_city.qml

# Rebuild after editing a shader (Qt Shader Tools)
/usr/lib/qt6/bin/qsb --glsl '100 es,120,150' -o qml/light.frag.qsb qml/light.frag
/usr/lib/qt6/bin/qsb --glsl '100 es,120,150' -o qml/city.frag.qsb qml/city.frag
```

The optional Python tools are specific to the original 5K Liftoff workflow. `tools/rebuild.py` needs both original 5120 × 2880 WebP files in `frames/` and a matching reference in `sources/<scene>.png`. It overwrites the corresponding rebuilt frame. `tools/daylight.py` renders a still, or a 30-second FFmpeg preview when no time is supplied. The preview uses the same logarithmic blend as the shader, with the video frames resized before blending.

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
