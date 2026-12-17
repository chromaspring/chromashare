# OSL World

[Compare the studio renders](gallery/README.md) · [Download the test scene](scene/OSL-World-Studio.blend?raw=true)

**A Blender extension by Chromaspring**

Switch among 60 procedural lighting presets spanning studios, skies, abstract patterns and large interiors without downloading HDRIs. The lighting is stored in your Blender file.

[Download OSL World 1.6.0 for Blender](dist/osl_world-1.6.0.zip?raw=true) · [View all presets](docs/presets.jpg)

![Studio, Color, Daylight, Twilight, Metal Studio, Smooth Gradients, Psychedelic and Large Rooms presets](docs/presets.jpg)

## Get started

1. Download the installable ZIP linked above and leave it zipped.
2. In Blender, open **Preferences → Get Extensions**. Choose **Install from Disk** from the menu, select the ZIP and enable **OSL World**.
3. Hover over the 3D Viewport, press **N**, then choose **OSL World → Use OSL World**.
4. Use Rendered shading or turn on **Scene World** in Material Preview. Click the large thumbnail for the picker or use the arrows to step through a category.

Existing scene lights still contribute. Hide them temporarily to compare the presets on their own.

## Preview the lighting

The selected thumbnail updates as you drag **Rotation** and **Power** (World Strength). It estimates the lighting on a mirror ball, or shows a forward view for rooms and patterns. The main thumbnail includes the blend. The second shows that layer on its own with its rotation offset. These previews use a fixed view and tone curve, so the result in your scene may differ. The other gallery images stay at their preset defaults.

**Viewport Gradient** fills the visible background with a vertical ramp derived from the environment colors, including the blend. It stays upright while orbiting. Choose **Ramp Type** below the switch to change interpolation. The detailed World still lights the object and appears in reflections. Disable **Viewport Gradient** to inspect the actual render background. Transparent film hides both backgrounds.

Use **Cycles** to repeat the viewport ramp. Each pass reverses direction. A count of 1 keeps the original gradient, 2 runs through the colors and back, and 4 produces two waves. Try **Ease** for soft waves or **Constant** for crisp bands. You can enter 1 to 64.

Viewport Gradient starts on for new Worlds. Enable it manually on earlier Worlds. OSL World switches it off for final renders and when saving the file, restoring the viewport display while the extension is running.

## Choose a category

Use the **Category** dropdown above the thumbnail. The arrows cycle through the selected category. Choose **All** to browse the full library. You can also select a category before clicking **Use OSL World**.

**Metal Studio** includes Chrome Strips, Satin Silver, Steel Bands, Black Titanium, Champagne and Burnished Copper. Rotate the World to place the highlights on your model. These presets light the material already on the object.

**Smooth Gradients** includes Silver Mist, Graphite, Glacier, Nectar, Iris and Sea Glass. Adjust **Top**, **Middle** and **Base** to set the three colors. **Tilt** angles the transition and **Contrast** controls its width. Use **Rotation** to turn it around the scene. Switching presets resets those color, tilt and contrast edits. Save a copy of the World to preserve a custom look.

On either Smooth Gradients layer, choose **Ramp Type** to interpolate with Ease, Linear, Smoother Step or Constant. **Shape** chooses a directional projection, a spherical falloff or a radial sweep. **Cycles** repeats the gradient across that shape. Each layer remembers these three choices as you browse. They affect the lighting and reflections independently of the viewport ramp.

**Psychedelic** adds 12 environments that wrap around the scene. Use **Phase** to slide the colors through the pattern, **Repeats** to change its density, **Twist** to bend it and **Warp** to control distortion. Repeats are rounded to whole numbers to close the seam. Use Rotation to find the center of a spiral. The thumbnails show the background facing +Y in Blender’s Standard view transform.

**Large Rooms** includes 12 stylized interiors, from Warehouse and Brick Foundry to Rose Cathedral, Glass Atrium and Night Terminal. Each projects the surroundings onto a virtual hall with luminous windows, skylights and accents. Rotate the World to aim the highlights. Adjust **Depth**, **Height** and **Skylight** on the base room, or edit **Wall**, **Window** and **Accent** colors. The room thumbnails look along +Y through a 15 mm lens. As with an environment map, the view responds to rotation but does not have translation parallax. The virtual floor is part of the sky and cannot catch shadows. Use a real plane for contact shadows.

## Blend two presets

Turn on **Blend Preset** beneath Power. The second picker starts with **Smooth Gradients → Silver Mist** at **50% Mix**. Click the second thumbnail or use the arrows to compare gradients. Its Category menu offers the same 60 looks as the main picker, including **All**. Each selection stays independent.

- Choose **Mode** to use Blender’s mixing operations such as Mix, Multiply, Add, Screen and Overlay. In Mix mode, **Amount** goes from the base preset at zero to just the second preset at one.
- **Rotation** turns the whole environment. **Rotation Offset** turns the second preset relative to the first. Power controls the final result. The blend affects the background, lighting and reflections.
- Turn off **Blend Preset** to bypass the second environment. Its preset, mode, amount and rotation are retained in the World. When enabled, two environments are evaluated for each sample.
- Worlds from 1.2 can retain an existing gradient remap. **Use Saved Remap** is visible on those Worlds when blending is off. Blending bypasses the old remap. Turning the blend off restores the previous setting.

## Adjust the lighting

**Rotation** and **Power** carry over as you switch presets. **Clean Background** (shown as **Clean Render Background** while the viewport gradient is enabled) hides the emitters from camera rays while keeping the gradient, reflections and illumination. **Restore Original World** switches back to the World that was active before setup.

The Studio and Color presets simulate softboxes and strips. Daylight and Twilight use sky gradients and discs. These environments are designed for lighting and reflections. They do not include photographed scenery.

## Choose a renderer

- **Native nodes** are the default and support Cycles with Apple Metal. The saved lighting renders without this extension. Install the extension on another machine if you want to browse the library there.
- **OSL** is optional. In Cycles, choose CPU or a compatible NVIDIA OptiX device, enable Open Shading Language, then choose **Use OSL Script**. The script is embedded in the file. Switch to **Use Native Nodes** before disabling OSL.

Switching between native and OSL creates a new World and copies the current control values. Choose the backend before keyframing because animation stays with the previous World. Other assets in your scene, including any original World textures, retain their own file dependencies.

## Build and test

The manifest targets Blender 5.0 and newer. The extension was tested with Blender 5.3 and 5.4 Alpha on Apple silicon. From the OSL-World directory, run the following commands with Blender on your PATH.

```sh
blender -b --factory-startup --command extension build --source-dir osl_world --output-dir dist
sh tests/run.sh
```

Set the environment variable `BLENDER` to the Blender executable path for the test script if needed. The checks use an isolated profile, install the ZIP, check live previews and viewport isolation, cycle through all presets, compare native and CPU OSL gradient renders, restore the original World, and reopen a native scene without the extension.

## License

Copyright © 2026 Chromaspring. Distributed under [GPL-3.0-or-later](LICENSE).
