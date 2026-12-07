# ami-voxelengine

An isometric voxel terrain engine for the classic **Amiga** (AGA), written in
**AmiBlitz 3.14** with inline 68k assembler where it counts.

It draws a huge, procedurally generated world as voxel terrain on an AGA lowres
256 colour screen (320 x 256, 8 bitplanes) in a square view. You can scroll,
rotate, zoom and tilt a free camera. The engine is aimed at emulators such as
AmiKit / Amiberry / UAE first. Sprites and bobs on top of the terrain come
later. The game it will power is still open.

## Features

- **Generated world:** 65536 x 65536 cells that wrap at the edges. Nothing is
  stored: heights come from seeded, hashed value noise (continents, hills,
  rough mountains) and are the same every time for the same seed.
- **Terrain types:** water, sand (beaches and deserts), grass, stone (steep
  and high ground) and snow, each with its own colour band in the palette.
- **Heightmap mode:** as an alternative, a 128 x 128 heightmap IFF repeated
  across the world, made from any picture with `tools/heightmap2iff.py`.
- **Clipmap level of detail:** seven detail levels from 1/4 cell to 16 cells
  per sample. Each keeps a 128 x 128 window around the camera (7 x 32 KB,
  whatever the size of the world) and only updates the rows and columns that
  scroll into view.
- **Orthographic voxel renderer:** draws front to back in 2 pixel columns with
  no overdraw, using only 16.16 fixed point integers in the inner loops. The
  angle, zoom and pitch are free (45 / 30 degrees gives classic 2:1 isometric).
- **Chunky to planar:** an assembler `C2P_Rect` converts the 1 byte per pixel
  chunky buffer to the bitplanes. Double buffered AGA display.
- **Map to screen projection** (`VoxIso_Project`) to place objects on the
  terrain.
- **Repeatable automated tests:** run for N frames from the CLI, then save the
  screen as an IFF and turn it into a PNG on the host.

## Controls

| Input                         | Action                                     |
|-------------------------------|--------------------------------------------|
| Joystick / cursor keys        | scroll                                     |
| Fire + left / right, `Q`/`E`  | rotate                                     |
| Fire + up / down, `A`/`Z`     | zoom                                       |
| `W` / `S`                     | tilt (look down more / less)               |
| `1`                           | back to classic isometric (45, 8, 30)      |
| `R`                           | new world (next seed)                      |
| `M`                           | switch generated world / `assets/heightmap.iff` |
| `ESC` / left mouse button     | quit                                       |

The yellow cross marks the terrain in the centre of the view. `LOD` shows the
current detail level and `TYPE` the terrain type under the cross.

## Requirements

- An AGA Amiga or an emulator (AmiKit, Amiberry, WinUAE / FS-UAE) with an AGA
  configuration
- AmiBlitz 3.14
- Optional, for building from VS Code / the shell: the AmiBlitz Bridge
  extension and its `AmiBridge.rexx` agent running on the Amiga
- Optional, for the tools: Python 3 with Pillow (`python3 -m pip install pillow`)

## Building and running

The main program is `ami-voxelengine.ab3`.

- **AmiBlitz:** open `ami-voxelengine.ab3` and compile / run.
- **VS Code (AmiBlitz Bridge):** press F6 from any file.
  `.vscode/settings.json` sets `amiblitz.mainFile`.
- **Shell:** with the Bridge agent running (and VS Code not using it at the
  same time):

  ```sh
  python3 tools/amibridge.py build ami-voxelengine.ab3
  python3 tools/amibridge.py run   ami-voxelengine.ab3
  ```

### Automated test run

```
ami-voxelengine <frames> <file> [<x> <y> [<angle> <zoom> <pitch>]]
```

This starts at world cell x, y with the given view, quits after `<frames>`
frames and saves the screen as an IFF to `<file>`. For example:

```sh
python3 tools/amibridge.py run ami-voxelengine.ab3 --args "100 build/shot.iff 64 64"
python3 tools/amibridge.py iff2png build/shot.iff shot.png --scale 3
```

## Project layout

```
ami-voxelengine.ab3     main program (engine demo / future game)
engine/                 reusable modules, one topic per file
tests/                  small programs that test single modules
assets/                 heightmap.png (editable source) and heightmap.iff
tools/                  host-side Python helpers
```

### Engine modules

Every function is prefixed with its module name.

| File                 | Prefix       | Purpose |
|----------------------|--------------|---------|
| `eng_display.ab3`    | `Display_`   | AGA display, double buffering, palette, text, IFF screenshot |
| `eng_c2p.ab3`        | `C2P_`       | chunky to planar (asm), the only code that knows about bitplanes |
| `eng_chunky.ab3`     | `Chunky_`    | chunky view buffer (1 byte per pixel), shown via c2p |
| `eng_input.ab3`      | `Input_`     | joystick, cursor keys, mouse (global `inp`) |
| `eng_random.ab3`     | `Random_`    | repeatable random numbers |
| `eng_heightmap.ab3`  | `Heightmap_` | 128 x 128 heights 0..255, IFF loading, generator |
| `eng_worldgen.ab3`   | `World_`     | the generated world: noise heights, dryness, terrain types |
| `eng_terrainlod.ab3` | `Lod_`       | clipmap detail levels around the camera, terrain colours and palette |
| `eng_voxeliso.ab3`   | `VoxIso_`    | free camera, voxel renderer, map to view projection |

Each module explains how it works in the comment block at its top.

### Tools

- `tools/heightmap2iff.py`: turns a picture into a heightmap IFF (brighter
  means higher). `--sample` writes an example island picture to start painting
  from.

  ```sh
  python3 tools/heightmap2iff.py assets/heightmap.png assets/heightmap.iff
  ```

- `tools/amibridge.py`: builds and runs programs on Amiberry from the shell,
  and converts IFF screenshots to PNG.

## Notes for AmiBlitz developers

A few things learned while writing this engine:

- Include paths are relative to the including file. The parent folder is `/`
  (AmigaDOS), not `../`.
- Module state is declared with `DEFTYPE` / `Dim` at the top of the include
  and used with `SHARED` in its statements. Statements take at most 6
  parameters.
- Blitz-mode-only commands compile only below a `BLITZ` directive. File access
  and memory allocation happen in Amiga mode, before `Display_Open{}` or after
  `Display_Close{}`.
- Inline asm: parameters arrive in d0..d5. Leave a4-a6 alone and save
  d2-d7/a2-a3. Labels are global, so prefix them with the module name.

## License

MIT, see [LICENSE](LICENSE).
