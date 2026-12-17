# ChromaShare

Blender tools by **Chromaspring**.

## OSL World

Light a scene with 60 procedural environments, from softboxes and metal studios to cathedral windows and psychedelic patterns. Blend two presets and turn the lights with a single rotation control. The World stays in your Blender file, with no HDRIs to download.

**[Download OSL World 1.6.0](OSL-World/dist/osl_world-1.6.0.zip?raw=true)**  ·  [Installation and controls](OSL-World/README.md)  ·  [Browse the source](OSL-World/osl_world)

[![Split Tone lighting on chrome, satin silver, porcelain and matte gray primitives](OSL-World/gallery/split-tone-studio.jpg)](OSL-World/gallery/README.md)

*Split Tone, rendered in Cycles with the World as the only light source.*

### Compare the presets

[Browse all 60 renders](OSL-World/gallery/README.md)  ·  [Download the reference sheet](OSL-World/gallery/OSL-World-60-Presets.jpg?raw=true)  ·  [Download the Blender scene](OSL-World/scene/OSL-World-Studio.blend?raw=true)

Each thumbnail uses the same camera, materials and exposure. The studio scene opens in Blender 5.3 or later and renders with **F12** even without the extension.

### Install

1. Download the OSL World ZIP above and leave it zipped.
2. In Blender 5.x, open **Preferences → Get Extensions**. Choose **Install from Disk** in the menu and select the ZIP.
3. In the 3D Viewport, press **N** and open **OSL World**. In a new scene, choose **Use OSL World**. The sample scene is already set up.
4. Switch to **Rendered** shading. Select a category, then use the arrows to compare presets.

The default native nodes work with Cycles and Apple Metal. The optional OSL mode supports Cycles on CPU and compatible OptiX devices.

[GPL-3.0-or-later](OSL-World/LICENSE) · © 2026 Chromaspring
