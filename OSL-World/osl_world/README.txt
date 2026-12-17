OSL World 1.6 by Chromaspring  /  Blender 5.x
Tested in Blender 5.3 and 5.4 Alpha on an Apple M4 Pro

Install the ZIP with Preferences > Get Extensions > menu > Install from Disk.
Enable OSL World. In a 3D Viewport press N, open OSL World and click Use OSL World.
Choose Rendered shading or enable Scene World in Material Preview.

Choose a Category from the dropdown before or after setup. Metal Studio has
six lighting rigs for reflective materials. Smooth Gradients provides six
three-color environments. Edit the three colors, tilt and contrast in the
sidebar. Switching presets resets these edits, so save a copy of your
World if you want to retain a custom gradient.

Each Smooth Gradients layer has a Ramp Type (Ease, Linear, Smoother Step,
Constant), Shape (Directional, Spherical, Radial) and Cycles. These persist
when changing presets. The main thumbnail approximates the combined lighting
at the current Rotation and Power (World Strength). The second previews the
other preset with its offset. Gallery thumbnails use their original settings.

Cycles repeats the ramp in alternating directions. Use 1 for a single pass,
2 for a pass and return, or 4 for two full waves. The maximum is 64.
Try Ease for smooth waves or Constant for hard bands.

Viewport Gradient shows the environment colors in a vertical ramp with its own
Ramp Type and Cycles controls. Turn it off to see the render background.
Lighting, reflections and final renders keep the original World. This option
starts enabled on new Worlds. Switch it on manually in older projects.

Click the large thumbnail for the gallery. The arrows step through the chosen
category. Rotation and Power persist across presets. Clean Background hides
the light shapes from camera rays while keeping their reflections and lighting.
Scene lamps are left in place and can overpower a World. For a clean comparison,
temporarily hide them. The outdoor looks are light gradients with sun discs.
They contain no landscape photos.

OSL World creates a new World. Restore Original World switches back to your
previous one. The current lighting is stored in the .blend. Sharing a native
scene requires no HDRI or extension on the rendering machine. Install OSL World
there if you want the preset picker. The small JPEGs in the extension are only
menu previews.

Native nodes are the default. To use the optional script, choose Cycles, select
CPU or supported NVIDIA OptiX, enable Open Shading Language in Render Properties,
then click Use OSL Script in the panel. The source is embedded in the file.
For Metal, select Use Native Nodes first, disable OSL and select GPU Compute.
OSL World does not change render devices. If your scene already uses other OSL
scripts they also need a compatible rendering device.

The Psychedelic category adds 12 procedural patterns. Edit Phase, Repeats,
Twist and Warp to change the design. The pattern previews show the World
looking along +Y in Standard view with reduced exposure.

Large Rooms adds 12 stylized industrial halls, cathedrals, atriums and
hangars. Set Depth, Height, Skylight and the three colors on a base room.
The environment rotates, lights the scene and appears in reflections. No
mesh is added. Use a real floor to receive shadows. Moving the camera does
not move you through the room. The previews use a 15 mm lens facing +Y.

Enable Blend Preset below Power to combine two environments. The second
picker starts at Smooth Gradients > Silver Mist with a 50% Mix. Open its
Category menu to choose any of the 60 looks. Change Mode and Amount or
adjust Rotation Offset to turn just the second preset. The main Rotation
turns both. Toggling blending off keeps your choices and restores the base.

Earlier Worlds with a saved remap keep that effect when blending is off.
Blending temporarily bypasses the old remap. Use Saved Remap is available
on those Worlds if you want to disable it.

Lighting in your scene will vary with the materials, camera, color management,
other lights and render engine.
