# Additional Picador via Kerosene

**Confirmed in offline story mode.** The original key was `0BF60E4074345147`. Kerosene's spawn job received a different key and returned a live entity. Reading back the model on the handle produced the same new key.

```text
BTVI spawn result=0 created=1
BTVI GET_ENTITY_MODEL=057143E075F87F7A matches_request=1 is_btvipic=1
```

## Reproduction on a local test copy

Use the development source and the compatible Blender Tools VI checkout. The release preview alone is insufficient. Supply your own game files. Keep generated data private. Use an isolated copy of the runner and a separate save profile.

1. Follow [the source build](../README.md#optional-vise-source-build) for the RPF Loader ASI and VISE 0.6.0. Use the same compiler architecture for both.
2. Run the following in a fresh private workspace. TOOLS is the Blender Tools VI repository. GAME is the original game data directory. All output folders must be new.

```text
python stage_pickup.py TOOLS GAME private/packs
python loose_stream.py TOOLS GAME private/packs/btvipic.rpf private/bodies
python model_overlay.py TOOLS GAME private/overlay --full --recipes --own-chassis --independent-lods --name-only --loose-metadata
python stage_runtime.py private/bodies private/runner --metadata private/overlay/addon
```

3. Use the staged runner files in a test copy beside larp.exe. Use the staged VISE ViceHook compatibility library there. Keep Kerosene.asi and its own data in plugins. Put the four private plugin packs in plugins/RpfLoaderVI. Keep the three loose fragments and three ZMT companions under mods/stream/btvipic/addon. The overlay's 22 binary pieces stay outside both the game and plugins.
4. The optional [Kerosene test](../tools/kerosene_trial.cpp) requires the [Kerosene 1.2 addon SDK](https://github.com/ACDevkit/Kerosene/blob/main/include/kerosene_addon.h). Build with an x64 Visual Studio developer prompt and put the resulting ASI in plugins.

```text
cl /LD /MT /O2 /EHsc /I SDK_INCLUDE tools\kerosene_trial.cpp /link /OUT:BTviCloneCheck.asi
```

5. For this process only, set LARP_FILE_PATCH_DIR to the absolute overlay folder. Set BTVI_TRIAL to `probe` and BTVI_STREAM_TEST to `1`. Launch the test runner with its usual game folder in offline story mode. Check the three VISE registered_addon lines, native catalog/valid/vehicle values of 1 and a successful load. Avoid spawning a High or Mid key.
6. In a separate test run set BTVI_TRIAL to `1`, with BTVI_DONOR_CONTROL unset, for one automatic Kerosene spawn seven metres in front of the player. The test verifies the model handle. This did not require a menu list entry. Use the base key for manual Spawn by Hash. The automatic job is the path verified here.

## Limits and rollback

The three-ZFT trial created the correct entity but showed a coarse stand-in. The verified six-file run also registered three separate type-11 resources named btvipic_vehicleinfostr, btvipic_hullinfo and btvipic_handlinginfo. The new definition references their JOAAT keys in a private array, while the donor keeps its original references. With this combination the pickup displayed a detailed exterior, wheels, glass, interior and bed.

The occupied vehicle handle matched the created entity and the game's player-in-vehicle check was true. After the player exited, nine samples verified an on-foot player and the continued existence of the original handle with the same model key. This measures a short interval only. Persistence across reloads is untested.

The test reused donor handling and appearance references. It proves creation of a distinct entity, not full physics or damage parity. End the test process and launch the original runner normally without these environment variables to return to stock data. Never distribute generated game resources or the local test profile.

## Launch and verify

The optional [PowerShell launcher](../run_trial.ps1) expects a separate prepared runner whose `bin` folder contains the staged runtime, launcher executable and plugins. Keep profile and cache directories separate. Start a fresh PowerShell process for the trial. Pass `-Runner`, `-Game` and `-Overlay` with local paths. Start with a read-only probe. Use `-Spawn` on a subsequent launch only when the catalog and load checks succeeded. Enter story mode and wait for addon initialization.

Run `python verify_spawn.py PID VISE_LOG LOADER_LOG RUNNER_ERROR_LOG` against the matching session. The utility checks registrations, catalog results, loaded status, the creation result and the exact handle identity. Keep a separate copy of the session logs before starting another run. A donor spawn must fail this check.

The optional photo test is for an isolated profile only. It changes the test world's clock, places the player in the verified vehicle and compares the occupied handle to the one returned by Kerosene. The standard launcher leaves this disabled. Do not select screenshots by vehicle appearance alone. The opening cinematic can show a different vehicle even after the spawn succeeds.
