We are building software for the classic AMIGA computer.
However, most users todau use emulators like AmiKit and UAE, as original hardware is scarce and expensive.
Unless explicitly asked to do it, do not optimize for original hardware. If asked for optimization suggest the simple most and most effective changes that keep the source code in a readable and understandable state for a human.
Only when explicitly asked, go further.

We will be using AmiBlitz 3.14 as our programming language, using our own AmiBlitz Bridge extension in VS Code.
AmiBlitz allows for optimizations through inline assembler, which will be very helpful in performance critical situations.

# Project: ami-voxelengine (demo program + reusable engine)

The game idea is still open. First goal: isometric voxel terrain from a heightmap on an AGA lowres 256 colour screen (320 x 256, 8 planes), in a square view; sprites/bobs will be mixed in later.

## Layout
- `ami-voxelengine.ab3` - main program (engine demo, later the game). F6 builds it from any file (`.vscode/settings.json` sets `amiblitz.mainFile`).
- `engine/` - reusable includes, one topic per file, every function prefixed with its module name:
  - `eng_display.ab3` (`Display_*`) AGA display, double buffering, palette copy, IFF screenshot
  - `eng_c2p.ab3` (`C2P_Rect`) chunky to planar, asm; the only code that knows about bitplanes
  - `eng_chunky.ab3` (`Chunky_*`) chunky view buffer (1 byte per pixel), shown via c2p
  - `eng_input.ab3` (`Input_*`, global `inp`) joystick / cursor keys / mouse
  - `eng_random.ab3` (`Random_*`) repeatable random numbers
  - `eng_heightmap.ab3` (`Heightmap_*`) 128 x 128 heights 0..255, IFF loading, generator
  - `eng_worldgen.ab3` (`World_*`) generated world, 65536 x 65536 cells (wraps): seeded hash value noise, heights, terrain types (water, sand, grass, stone, snow); or the stored heightmap repeated
  - `eng_terrainlod.ab3` (`Lod_*`) clipmap: per detail level (1/4 .. 16 cells) a 128 x 128 window around the camera, filled from `World_*` as it moves; colours per terrain type and palette
  - `eng_voxeliso.ab3` (`VoxIso_*`) free camera (position 16.16 fixed point, angle, zoom, pitch), voxel renderer into the chunky buffer, map -> view projection
- `tests/` - small programs that test engine modules (e.g. `test_c2p.ab3`).
- `assets/` - `heightmap.png` is the editable source of `heightmap.iff`.
- `tools/heightmap2iff.py` - picture -> heightmap IFF (`--sample` makes an example island).
- `tools/amibridge.py` - build / run on Amiberry from the shell, and IFF screenshot -> PNG.

## AmiBlitz rules learned here
- Include paths are relative to the including file; the parent folder is `/` (AmigaDOS), not `../`. Engine modules include each other by plain file name.
- Global state of a module: `DEFTYPE`/`Dim` at the top of the include, `SHARED` in its statements. Statements take at most 6 parameters.
- `BLITZ` / `QAMIGA` are compiler directives (positional) and runtime commands. Blitz-only commands (`CreateDisplay`, `BlitzKeys`, `RawStatus`, ...) only compile below a `BLITZ`. `Display_Open{}` contains `BLITZ` and `Display_Close{}` contains `QAMIGA`; other modules put Blitz-only statements between two never-called marker statements (see `eng_input.ab3`).
- Files, memory allocation and loading only in Amiga mode: before `Display_Open{}` or after `Display_Close{}`.
- No `SeedRnd`: use `eng_random.ab3`.
- Constants (`#NAME`) can only be whole numbers; use a `.f` variable for fractions.
- Compiler error line numbers don't count the XTRA header (79 lines), so in the Problems panel they appear that many lines too early.
- Blitz BitMaps start with the OS BitMap struct: bytes per row at offset 0, plane pointers at offset 8.
- Inline asm: parameters arrive in d0..d5; leave a4-a6 alone, save d2-d7/a2-a3; labels are global, so prefix them with the module.

## Testing
Only one client can talk to the Bridge agent at a time. Ask before building through `tools/amibridge.py` while the user may be building or running from VS Code.
`ami-voxelengine <frames> <file> [<x> <y>]` quits after `<frames>` frames and saves the screen as IFF. With the agent running:
`python3 tools/amibridge.py run ami-voxelengine.ab3 --args "100 build/shot.iff 64 64"` then
`python3 tools/amibridge.py iff2png build/shot.iff shot.png --scale 3`.
