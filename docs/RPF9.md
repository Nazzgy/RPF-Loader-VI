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
| 0x0C–0x19 | 14 | Preserve. Meaning not established here |
| 0x1A | 2 | Section count S |
| 0x1C | 4 | Section block length B |
| 0x20 | 2 | Total column count C |
| 0x22 | 2 | Trailing column count T |
| 0x24 | 4 | Entry count N |
| 0x28 | 4 | Unresolved here |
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

## 4. Regression procedure

1. Build with `build.cmd` and run `python -m unittest -v`. Set `BTVI_TOOLS` and `BTVI_TEST_GAME` for local integration checks. Keep fixtures and game data private.
2. Run `python compare_headers.py TOOLS GAME PACKAGE` on an isolated local data set. Record any counts that changed before updating the expected values.
3. Stage into a new directory with `python stage_pickup.py TOOLS GAME OUTPUT`. Read all nine entries back and check keys, data types, resource flags and payload bytes. Check that the independent reader agrees with the C++ test executable.
4. Keep archive requests, plugin reads, engine catalog checks and spawn results separate. A path request does not prove a successful mount. A plugin read does not prove vehicle registration.
5. For a runtime vehicle test, require the stock donor to remain valid. Record the candidate's catalog, validity and vehicle checks, then verify the spawned entity has the candidate key. A menu alias for the original vehicle does not pass.
