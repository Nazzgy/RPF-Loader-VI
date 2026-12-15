# RPF9 format notes and regression checks

These notes describe the local GTA VI archives measured with [compare_headers.py](../compare_headers.py) and the [Blender Tools VI reader](https://github.com/Nazzgy/Blender-Tools-VI/blob/main/blender_tools_vi/archive.py). This is a partial description. Field names describe how the reader uses the bytes. Do not treat unknown fields as disposable padding.

**Safety rule for testing**. Keep the packages from [sample.py](../sample.py) and [stage_pickup.py](../stage_pickup.py) in the plugin registry. Do not add them to a game change set as `RPF_FILE`. The two readers accept different layouts. The first direct engine trial crashed.

## 1. Header

Integers below are unsigned and little-endian. Offsets are relative to the beginning of the current archive, including a nested archive. Sizes are bytes unless a row specifies units.

| Offset | Width | Reader interpretation |
| --- | ---: | --- |
| 0x00 | 4 | Magic bytes `39 46 50 52` (`9FPR`) |
| 0x04 | 4 | End of the complete table of contents, exclusive |
| 0x08 | 4 | End of the indexed area, exclusive |
| 0x0C | 4 | Final block size according to the external reference. Excludes any preceding gap |
| 0x10 | 8 | Archive ID according to the external reference |
| 0x18 | 2 | Measured marker 0x7A00 on the drawable control |
| 0x1A | 2 | Section count S |
| 0x1C | 4 | Section block length B |
| 0x20 | 2 | Total column count C |
| 0x22 | 2 | Trailing column count T |
| 0x24 | 4 | Entry count N |
| 0x28 | 4 | Archive class according to the external reference |
| 0x2C | 1 | Row index width W in bytes, reader accepts 1, 2 or 4 |
| 0x2D | 1 | Preserve |
| 0x2E | 1 | Selector byte. Measured value 9 in all stock headers sampled |
| 0x2F | 1 | Preserve |
| 0x30 | 4 | Section block tail length used by the archive reader |
| 0x34–0x3F | 12 | Preserve |

The first 64 bytes are sufficient for a bounds preflight. Use the archive reader for the decoded column descriptors. The following calculations use mathematical integers. Check for overflow before arithmetic in fixed-width code.

```text
align(n, a) = ceil(n / a) * a
section_base = 64 + align(8 * S, 16)
descriptors  = align(section_base + B, 16)
row_indexes  = descriptors + 24 * C
values       = align(row_indexes + N * W * (C - T), 8)
values <= index_end <= toc_end <= archive_size
```

Check `0 <= T < C <= 128` before subtracting. A valid header alone does not establish that the descriptor offsets, payloads, signature or game registration are valid. Do not equate the first payload offset with the table end. In the drawable control the first payload starts at 4,096 while the table ends at 928.

## 2. Columns and rows

A 24-byte descriptor begins with a 64-bit field ID, a 32-bit value count, a 32-bit relative byte offset, a 16-bit stride and a 16-bit flag word. Preserve the final four bytes. For indexed columns the address is `values + relative_offset + index * stride`. Skip absent columns. The plain writer uses 255 for an absent one-byte index. Never dereference an index outside the value count. Trailing columns do not consume row indices. Their storage follows the indexed area. Do not infer the trailer length solely from the entry count.

| Field ID | Interpretation | Observed stride |
| --- | --- | ---: |
| `73BCB72DCE74F11F` | 64-bit name key | 8 |
| `B7076B6245D35FB5` | JOAAT name key on the six metadata controls | 4 |
| `97C27D974803FFEC` | Array reference into the section 4 dictionary | 8 |
| `D07A10F04686160D` | Four floating-point values per tested body, semantics unknown | 8 |
| `33F70DFAF2C50989` | Ordinary file descriptor | 24 |
| `BA180AFB232D1B4B` | Resource descriptor | 20 |
| `E0C12D7A5D4884C5` | Chunk information in the measured controls | 8 |
| `B6F5BDB2C66DA2E9` | Trailing column in the measured controls | 8 |
| `4EAA16DD829995BC` | Compact file descriptor used by the original plugin sample | 16 |

Name keys use the low lane of MurmurHash3 x64 128 over lowercase UTF-8 with seed zero. A 32-bit JOAAT metadata reference is a separate identity. Use the stem for a typed entry. Check both name key and kind on readback.

### Ordinary files

The 24-byte form contains three 64-bit words. The reader takes the low 40 bits of the first two as offset and stored length in 16-byte units. The first word also carries the kind in bits 40–47 and flags in bits 48–55. The third word gives the decoded length in its low 44 bits. Preserve other bits when studying an original.

### Resources

The first two 32-bit words encode page sizes and flags. Preserve both raw words. The reader uses `virtual = word0 & 0x7ffffff0` and `decoded = virtual + (word1 & 0xfffffff0)`. The next two words give stored length and offset in 16-byte units. Bytes 16 and 17 carry kind and flags. ZFT uses kind 3 and ZMT uses 11 in the measured data. A ZMT may use an ordinary file descriptor or a resource descriptor.

For a nonzero virtual part the reader skips a 16-byte prefix before decoding data. The typed plugin writer emits a zero prefix for its uncompressed payload. That convention is only verified with the plugin and the independent reader. Always check that the stored extent fits inside the enclosing archive and that decoded bytes match the source.

## 3. Measured controls

| Case | Bytes | Table end | Index end | Sections | Columns | Trailing | Rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock drawable | 26464 | 928 | 896 | 4 | 5 | 1 | 3 |
| Stock pickup | 514812688 | 772320 | 697568 | 5 | 8 | 1 | 7474 |
| Stock vehicle metadata | 57128800 | 137024 | 117392 | 4 | 6 | 1 | 1962 |
| Legacy marker | 160 | 0 | 144 | 0 | 2 | 0 | 1 |
| Corrected marker | 160 | 144 | 144 | 0 | 2 | 0 | 1 |
| Typed pickup bodies | 14195904 | 240 | 240 | 0 | 3 | 0 | 3 |

The census covered 22 physical files and 4,351 direct nested headers. All passed the bounds check and had nonzero section and trailing counts. This evidence is scoped to the measured installation. The selector and column counts are observations, not constants to paste into a new header.

**Failure record**. The old writer zeroed the complete table end. Both readers used the index end, so the round trip masked the error. A trace recorded six path requests for the legacy marker followed by an access violation. An intact stock drawable at a different path also received six requests and reached story scripts. The two trials differed in more than one field. The failure cannot be attributed to the zero field alone. The corrected marker was tested only through the plugin.

**Typed runtime trial**. The plugin read all nine vehicle entries. Kerosene reported vehicle kind 1 for Picador and unknown kind -1 for btvipic. The game reported zero for all three candidate catalog checks before and after the spawn attempt. The spawn returned 2 and created no entity. This tests the plugin transport only.

## 4. Sections and asset references

The local `compare_headers.py --sections` census found section 6 in 4,373 of 4,373 headers and section 4 in 1,398. These counts establish section presence only. They are not cryptographic verification.

[Kerosene's format research](https://kerosene.gg/research/formats/rpf9/) describes section 6 as the archive signature. [OpenRage's archive guide](https://github.com/ragetools/openrage/blob/main/docs/guides/GTA_VI_Modding.md) also distinguishes rebuilding a directory from preserving an existing signed table. A new name changes the table. The plugin does not issue signatures. The original crash log does not establish a signature failure.

The measured section IDs are 1, 5, 6 and 9 in the drawable and metadata controls. The pickup archive also has section 4. Its dictionary contains 187 distinct sorted keys. Of these, 167 occur directly in the texture dictionaries. The other 20 resolve through global texture aliases. Section 9 lists kinds 2, 3 and 11 for the pickup archive. The trailer has its own row indices before the values. On the pickup control, 7,474 two-byte indices and 7,474 eight-byte values occupy 74,752 bytes including alignment.

The base, Mid and High Picador entries reference 22, 52 and 52 dictionary entries respectively. Every referenced key also appears in the corresponding decoded body. Mid and High use the same set. One base key is absent from both. Preserve order and separate LOD lists. This check covers the sampled bodies only.

The plugin stores three private lists under the renamed stem plus `/texture_refs`, each a sequence of little-endian 64-bit keys. These lists are not native section 4. Its four-column metadata packages use a fourth indexed JOAAT column. Keys are computed from the destination stem. A duplicate hash rejects the entire incoming package. The three body entries have no JOAAT column.

### Loose-resource experiment

The [VISE VFS guide](https://github.com/letilav0/VISE/blob/v0.6.0/docs/vfs-modding-guide.md) describes registering additional loose ZFT files. This is a separate runtime and is not included in the plugin. [loose_stream.py](../loose_stream.py) prepares local files for a compatibility trial without launching a game or installing a runtime.

Run `python loose_stream.py TOOLS GAME BODY_PACK NEW_DIRECTORY`. Use the renamed three-entry btvipic.rpf from the current staging tool. The exporter checks both name slots, original resource flags and byte-for-byte reversibility for each LOD. Keep output private. Set BTVI_BODY_PACK along with the other local test variables to exercise all three files.

The experimental 16-byte stored header follows the [RSC8 layout described in OpenRage's RPF8 reader](https://github.com/ragetools/openrage/blob/main/crates/io/or-io/src/container/rpf/layout/rpf8.rs). That implementation is for another game. Local testing below checks this specific sample. A local round trip alone cannot establish compatibility.

The first local VISE test registered three ZFTs after the script bridge started and left the model unknown. With the identical files under `mods/stream/btvipic/addon/`, VISE logged three new type-3 entries before the launcher delivered the model list. The immediate parent name is significant. The native checks IS_MODEL_IN_CDIMAGE, IS_MODEL_VALID and IS_MODEL_A_VEHICLE then all returned true twice for both btvipic and picador.

In the next run, HAS_MODEL_LOADED changed from false to true for both the original and the new key after REQUEST_MODEL. The test did not query the High or Mid names as separate cars. They belong to the candidate's LOD set.

## 5. Regression procedure

1. Build with `build.cmd` and run `python -m unittest -v`. Set `BTVI_TOOLS` and `BTVI_TEST_GAME` for local integration checks. Keep fixtures and game data private.
2. Run `python compare_headers.py TOOLS GAME PACKAGE` on an isolated local data set. Record any counts that changed before updating the expected values.
3. Stage into a new directory with `python stage_pickup.py TOOLS GAME OUTPUT`. Read all eleven body and metadata entries and the three texture lists back. Check keys, data types, resource flags and payload bytes. Run `build\check.exe OUTPUT pickup` to verify lookup in the C++ reader.
4. Keep archive requests, plugin reads, engine catalog checks and spawn results separate. A path request does not prove a successful mount. A plugin read does not prove vehicle registration.
5. For a runtime vehicle test, require the stock donor to remain valid. Record the candidate's catalog, validity and vehicle checks, then verify the spawned entity has the candidate key. A menu alias for the original vehicle does not pass.

## 6. Vehicle catalog regression

The measured vehiclecontent PSIN has two ordered name arrays. The root at +64 lists 327 lowercase names. The lights record at +32 has the same order after case folding, with 15 differences in spelling case. The separate Priority_1 array has 329 values including two repetitions. Its order differs from both string lists.

The candidate inserts the new stem into both string arrays and inserts its JOAAT after the donor in Priority_1. This placement is an experiment. Keep the two original merged entries first and preserve every stock name and priority occurrence. The five string arrays share one region, so growing a list also moves the following slices.

The older candidate only extended the merged list. Test discovery independently with the metadata reader and the union of stock and supplemental resource keys. Expect 328 names and 330 priority occurrences. The Picador copy has an individual vehicleinfo resource, a merged-list entry and its own lights resource. Verify that both light IDs resolve. Compare the counts of local, shared and unresolved references in all 21 recipes. These checks do not prove the engine reads this plugin registry.

The optional `--own-chassis` trial requires `--recipes`. It creates a separate body element and mod record in the merged resource. The preset and each of the 21 copied configurations now point to that mod. The donor still resolves through its original element. To stay within the decoded byte budget the writer shares byte-identical scalar arrays and checks the contents of every original variation array after rebuilding. This does not register a new streaming file.

## 7. Launcher file overlay measurements

The local Gimzzy build accepts a process-local `LARP_FILE_PATCH_DIR`. The loader's standalone developer tool [model_overlay.py](../model_overlay.py) builds private data files outside the installation. Keep these out of Git and away from the ASI package scan. No game executable or archive is written.

The launcher indexed a control containing original compressed chunks but refused to serve it because the lengths differed. For the measured single-chunk resource it expected the 26,083,328 decoded bytes, excluding the 16-byte resource prefix. The ordinary vehiclecontent entry expected 30,904 decoded bytes. Stepping from one chunk to the next uses the aligned stored size, even though each replacement must match the decoded size. The pickup registry used 20 chunks. Sixteen produced served messages. The other four were uncompressed and matched the original bytes exactly.

Distinguish a directory scan, a served read, a field read by the engine, a positive catalog lookup and a successful spawn. A successful launch without the overlay is the fallback control. No session should depend on persistent edits to the launcher's settings.

### Positive control

A one-session bounds control changed the pickup archetype's maximum X in an external working copy from 0.962493 to 0.978118. The game returned 0.978118 through GET_MODEL_DIMENSIONS. This confirms consumption of the class registry. The original archive remained untouched. It does not show that the engine consumes extra root entries in lights_and_vehicleinfo. The standard generator does not include the bounds change.

The next run reported 0.962493 again. Every one of the 327 measured stock vehicle names also matched a ZFT or ZDR key in the mounted vehicle directories. The clone has a matching entry in the ASI registry only. Whether native streaming requires this match before accepting a new vehicle remains open.

### Model trials

The original merged resource has 85,894 root references including 327 model definitions. The experiment keeps the decoded length unchanged and verifies every original region against a rebuilt copy. It can add an independent model definition, then 21 configurations, 15 variations and one preset. The pickup class trial keeps the existing fragment names to reuse stock geometry under a new model key. It shares identical triples of LOD flags in the local copy. No synthetic archive is passed to the native RPF reader.

Adding the model definition alone, supplying the catalog and class registry, adding recipes, and placing the group adjacent to the donor all returned an unknown model for the candidate. A private [Kerosene trial](../tools/kerosene_trial.cpp) uses the Kerosene 1.2 SDK and is excluded from release ZIPs. When explicitly enabled by BTVI_TRIAL=1 it attempts one spawn, then checks the identity of any returned entity. No entry is inserted into the menu's name list.

The name-only control retained Picador's auxiliary keys. A separate slot-order control exchanged the physical donor and candidate records and corrected the two logical references. Both runs still returned donor kind 1, candidate kind -1 and spawn code 2 with no entity. Reordering those records did not resolve registration.

### Existing fragment control

The paired test adds model definitions for `btvipic` and `picador_hi` to an external copy. Both use the same donor. Neither has a dedicated preset in this test. Only the latter has a native fragment of the same name. The untouched `picador_mid` is the negative control. The original pickup remains present.

Without the overlay only `picador` passed IS_MODEL_IN_CDIMAGE, IS_MODEL_VALID and IS_MODEL_A_VEHICLE. With all three resources supplied, `picador_hi` passed all three queries in two independent runs. Both `picador_mid` and `btvipic` remained negative.

**Keep fragment controls read-only.** Kerosene identified the High fragment as a vehicle after the overlay. During a spawn attempt the game exited before returning a handle. This does not establish a cause or a successful spawn. The probe now refuses to spawn the fragment control. A positive lookup alone is insufficient to validate a new vehicle.

Removing the pickup class overlay preserved the positive High result. Removing the vehiclecontent overlay as well produced the same result. Thus a change to lights_and_vehicleinfo alone was sufficient to change the three catalog answers for the existing High key. It was insufficient for the new btvipic key. This is a registration experiment, not evidence that the underlying fragment can be spawned as an independent car.

Reversing the order of the two new definitions left both results unchanged. A matching native fragment is a candidate explanation. This comparison alone does not establish a universal requirement. The safe diagnostic mode sets BTVI_TRIAL to `probe` for the process. It queries the four keys without enabling the Kerosene spawn job.

### LOD and assembly controls

The independent LOD test added a dedicated name array for the candidate body, Mid and High to the external pickup registry. All twelve modified chunks were served. None of those names had a matching entry in the original pickup archive. The candidate remained unknown, so a separate LOD record was insufficient.

### Internal fragment names and load order

The Picador bodies contain two referenced strings in the virtual region. The pointer at +168 addresses the stem, which has two pointer references. A second string ends in `.#ft` and has one pointer reference. The private plugin export replaces these two slots at equal width. The test renames all three fragments back to their original stems and requires byte equality. Do not apply this fixed-layout writer to arbitrary donor names.

In the timed control the launcher's merged-definition read preceded the first Picador body read by 9.18 seconds. The first native queries already reported High as a valid vehicle. HAS_MODEL_LOADED still returned false before the explicit request. Both virtual chunks of High were read after the request and its loaded status changed to true. The loader saw no virtual Mid chunk in this interval. This separates initial catalog lookup from payload string handling.

Do not add batch drawables or metadata names as vehicle definitions for comparison. An experimental mixed-kind overlay terminated before the first script callback, so it provided no usable comparison. In the subsequent stable run the Batch key passed catalog and validity checks but failed the vehicle check. The runtime can query these keys without creating definitions for them.

In the original High trial, the class had three resolvable stock LOD references but the merged resource had no matching preset, configuration or variation. The stock Picador has one preset, 21 configurations and 15 variations. Every configuration reaches the donor chassis through the same part reference. Test this relationship by following the configuration's parts to the part record and its element keys, then comparing the element's model key.

A separate experiment supplied the High definition with a new preset, 21 configurations and 15 variations. It preserved the ordered part lists and shared the original chassis. Both the donor and the High key transitioned from HAS_MODEL_LOADED false to true after a model request. This only tests loading. Entity creation and the requested model identity must be verified separately.

The filled control also terminated during creation without an entity handle. Restoring those rows alone did not resolve the failure. Do not retry fragment creation based on a positive HAS_MODEL_LOADED result. The Kerosene test accepts only the new vehicle key or the exact original Picador key in explicit donor-control mode. A donor spawn is always recorded separately from candidate success.

The same Kerosene spawn job with the original Picador and no file overlay returned success and a nonzero handle. GET_ENTITY_MODEL returned `0BF60E4074345147`, which matches the donor and differs from `057143E075F87F7A`. Keep that distinction in the log.

All 24 stock pickup archetypes had the order High, Mid, Base and matched their own key in the third slot. The High control matched its own key in the first slot. Its references all existed, but did not make up a correctly named independent set. Conversely, the separate candidate set had the right order but lacked native entries. Neither case establishes a cause for the crash.

### Handling reference correction

The earlier writer treated every 32-bit value equal to the donor name hash as a model identity. That lost a required reference. Case-sensitive JOAAT of `handlingId` gives 0xEC41BD9C and `handling` gives 0xFB1F80FF. The base handling table has 1,097 records and 1,096 unique HandlingName keys. Picador resolves once. The control fragment and the new stem have no matching handling entry.

All 327 stock models and 3,879 configurations have a valid handling link. So do all 4,642 variations with nonzero handling. Preserve these fields on a stock clone. Resolve configuration ownership through its preset at +16, then the model key at +24 in the preset. The previous missing link could affect vehicle creation, but the crash cause remains unverified. Keep fragment spawns disabled.
