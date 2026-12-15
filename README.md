# RPF Loader VI

[Download the Windows x64 preview](https://github.com/Nazzgy/RPF-Loader-VI/releases/tag/v0.1.0-alpha.1) · [Installation](INSTALL.md) · [Český návod](INSTALL.md#instalace)

An experimental read-only ASI plugin for ViceHook. It scans the adjacent `RpfLoaderVI` directory on its first script callback and exposes entries to cooperating plugins through `RpfVIRead`.

**Development milestone.** Kerosene created an additional Picador named `btvipic` and GET_ENTITY_MODEL returned its distinct key `057143E075F87F7A`. This was an offline test using the optional VISE runtime and Gimzzy file overlay. The published preview remains a plugin-local reader. Its sample alone cannot spawn a car.

## What works today

| Check | Result |
| --- | --- |
| Load beside Kerosene in a local story-mode session | Both ASI modules loaded |
| Read the synthetic pack during a game script callback | One entry loaded, `sample_read=1` |
| Read the same payload with [Blender Tools VI](https://github.com/Nazzgy/Blender-Tools-VI) | Key and payload matched |
| Spawn an additional stock vehicle via Kerosene | Confirmed in development with early VISE VFS registration |
| Mount a synthetic plugin RPF directly in the engine | Unsupported |

This independent experiment targets future GTA VI PC modding. Compatibility with the upcoming PC release is unknown. The repository includes a synthetic example and no game assets. Use only trusted packages.

## Build and test

Use an x64 Visual Studio developer command prompt with C++17 and Python 3.

```bat
build.cmd
python -m unittest -v
python sample.py build\sample.rpf
build\check.exe build
```

The sample generator creates a new file exclusively. Use an empty output path. Keep game archives, saves and runtime binaries out of Git.

## Install

1. Close the game. Place `build/RpfLoaderVI.asi` beside `ViceHook.dll` in the launcher's mods folder.
2. Create `mods/RpfLoaderVI/` and put the generated `sample.rpf` inside.
3. Start the game. Check ViceHook.log for plugin discovery, then wait for the first script tick. Look for `sample_read=1 scope=plugin` in `mods/RpfLoaderVI/loader.log`.
4. Close the game before changing packages or removing the ASI and its folder.

## Supported packages

The released preview supports the two-column sample layout. Development builds also accept a three-column body layout and a four-column ZMT layout with the donor's resource page flags. Both use 1–255 unique 64-bit keys, one-byte row indices, uncompressed payloads and 16-byte alignment. The plugin accepts up to 64 MiB total per scan. Use distinct keys across packages. If a collision occurs the later package is rejected as a unit. Directory order is unspecified. Stock archives require a separate reader.

### Header comparison

See the [RPF9 field reference and regression procedure](docs/RPF9.md) for offsets, resource layouts, scope and measured controls.

Run `python compare_headers.py TOOLS GAME PACKAGE [PACKAGE ...]` with the Blender Tools VI checkout, a local game folder and one or more files. This is a read-only structural check. Passing bounds checks does not establish engine compatibility.

| Archive | Table end | Index end | Sections | Trailing columns |
| --- | ---: | ---: | ---: | ---: |
| Stock drawable control | 928 | 896 | 4 | 1 |
| Original plugin marker | 0 | 144 | 0 | 0 |
| Corrected plugin marker | 144 | 144 | 0 | 0 |
| Typed pickup bodies | 240 | 240 | 0 | 0 |

Across 22 physical archives and 4,351 nested headers in the local test, every index ended within the table, every archive had sections and trailing columns, and the selector was 9. The original fixture violated the table bounds. The legacy reader ignored that field. New writes set it and the typed reader enforces it. The exact cause of the earlier engine failure is unresolved.

## Vehicle registration research

### Optional VISE source build

The local development integration uses [VISE VFS 0.6.0](https://github.com/letilav0/VISE/tree/v0.6.0/plugins/vise-vfs) under its MIT license. It is separate from the published preview ZIP and is not required by the Blender addon. VISE runs native code. Review the pinned checkout and keep staging output private. The model files contain game data.

1. Build the ASI with `build.cmd`. Run `build_stream_runtime.ps1` from PowerShell with Git, CMake and Visual Studio installed. The script checks out the pinned VISE source, builds its runtime, VFS and compatibility components and runs the upstream tests. The Windows build needs the ImGui component even without the VISE trainer.
2. Run `python loose_stream.py TOOLS GAME BODY_PACK NEW_DIRECTORY` for the private three-body package. Run `python stage_runtime.py NEW_DIRECTORY FRESH_STAGE` to prepare a separate runner layout. Both commands refuse existing destinations. The stage includes VISE and ImGui notices, the RPF Loader VI ASI, three ZFTs, settings and a hash manifest.
3. Keep the staged files separate from the stock game archives. The VISE runner has its own ViceHook implementation. Do not mix it with another copy of ViceHook. A local Kerosene installation and its data belong in the test runner's plugins directory. The private RpfLoaderVI data directory still belongs beside its ASI.

The runtime stage alone does not supply the model definitions. Test the metadata overlay separately. A scan count of three only confirms file discovery. Require runtime registration, a positive game catalog check, a returned entity and its exact model key before reporting success.

**Keep the immediate parent directory named `addon`.** The path is `mods/stream/btvipic/addon/btvipic.zft`, with Mid and High beside it. In [the pinned VISE implementation](https://github.com/letilav0/VISE/blob/v0.6.0/plugins/vise-vfs/src/stream_index.hpp#L290-L304) this schedules registration at archive mount. The local trial without that subdirectory registered three files only after the script bridge started. The catalog query then returned unknown.

The [verified trial](docs/Picador-trial.md) records the metadata options, runner layout, checks and limits. It uses no replacement of the original vehicle.

For local research, `stage_pickup.py` takes a Blender Tools VI checkout with `Registry.with_vehicle`, a game root and a new private output directory. Its four test packs contain game data. Keep them private. They exercise plugin-local reads of bodies, the class registry, companion metadata, a candidate merged file list and per-LOD texture keys. The optional `BTVI_TRIAL=1` diagnostic compares the donor and candidate against the engine catalog twice on the script fiber. A value of -1 indicates an unavailable query. No automatic spawning is included in this plugin.

**Keep the plain plugin packages inside the plugin directory.** A direct engine test of a synthetic package terminated the game during startup. The engine's RPF_FILE mechanism and this plugin's two-column test reader have different requirements.

`loose_probe.py` is a developer experiment outside the install ZIP. It stages a temporary story manifest pointing to a copy of the stock VFX change set. Never stage over existing files. Clean with the same options after the test. The script compares the files with its expected output before removing them. The catalog trial has not registered a vehicle.

## Consumer API

```cpp
extern "C" size_t RpfVIRead(uint64_t key, void* dst, size_t capacity);
extern "C" size_t RpfVIReadMetadata(uint32_t joaat, void* dst, size_t capacity);
```

Resolve the exports from the loaded ASI. The development build adds RpfVIReadMetadata for 32-bit JOAAT lookups within plugin metadata. A null destination queries size. Zero means absent. The function copies only when the buffer is large enough and always returns the required byte count for a known key. The sample key is `0x94AB24C8A76D7E6E` for `btvi/probe.txt`. Its payload is 14 bytes including the final LF.

## Story phase test

The local developer probe distinguishes inclusion of a change set from requests for its files. In the measured story startup, each of the three custom definitions was queried three times. Only the default group triggered requests for its stock RPF control. No candidate vehicle catalog was requested.

| Group in the story pack | Definition requests | Stock RPF requests | Catalog requests |
| --- | ---: | ---: | ---: |
| GROUP_DEFAULT | 3 | 6 | 0 |
| INIT_LEVEL_WITH_MAP_UNLOADED_PRE | 3 | 0 | 0 |
| INIT_LEVEL_WITH_MAP_UNLOADED | 3 | 0 | 0 |

This tests the story pack only. The last two groups are present in the base pack, which has a different load order. Do not infer that the base groups are inactive. The test temporarily relocates three VFX references, so restore the stock layout before normal play. The controls are unchanged nested archives.

Run the inventory suite on a clean baseline. The staged phase test adds three physical RPF files and invalidates the 22-file baseline until cleanup. Keep the loader's menu input script local to one run. Check the runtime log for acceptance before relying on it. The tested launcher accepted a process-relative time but rejected the newer input-relative syntax.
