# Y2slay 1.0 foundation implementation

This is ongoing implementation of the owner's stable-release brief. A stable/hardware-qualified 1.0 is not declared by these tests.

## Real long-book fix

The previous direct MOV decoder failed a genuine 20-hour AAC file: 1,164,412,329 bytes and 3,098,403 samples. Under its 32 MiB allocation guard it returned success with zero PCM; a 64 MiB guard still failed. Raising the guard to 128 MiB produced audio but the native QEMU process peaked around 170 MiB. Raising the memory limit is not the fix.

`m4b_decode.py` pages original MP4 sample tables, keeps bounded timing/offset checkpoints and remuxes at most 20 seconds / 8 MiB of compressed audio into each temporary self-contained window. FFmpeg decodes each small window under the existing 32 MiB single-allocation guard. Media packets are copied only for the current window. AAC edit-list priming and seek preroll are retained; window PCM feeds the existing bounded queue, pitch/volume/timer/bookmark logic. Existing advanced layouts retain the old guarded decoder path. Decoder process groups allow seek/stop to terminate the window producer and its own codec child without waiting. USB media-test uses the same backend and verifies actual PCM output.

Actual generated dense AAC 695,413,567 / 1,164,412,329 byte files and ALAC 755,047,352 byte file passed native decoder tests at start/middle/end. Native 32-bit Python read and remuxed an audio packet at offset 1,151,958,794; native decoding of that window passed. This is actual encoded media, not sparse padding. Decoder QEMU process peaks were about 19–22 MiB and reader peaks about 13–14 MiB in these bounded tests; temporary-window storage is bounded separately. Host/QEMU results are not speaker or long-session console qualification. `test-large-m4b-target.py` reproduces all cases and emits a compact report; gigabytes of fixtures are not published as artifacts.

## Icon caching

Decoded/resized game icons persist as fixed 48×48 RGBA thumbnails in `.art-cache/thumbs`. Keys fingerprint path, inode, nanosecond ctime/mtime, size and conversion version; the cold startup scanner does not read every image payload. Normal edits/replacements invalidate the cache. Bad or linked cache entries are rejected. At most 1,024 thumbnails are reserved, including future writes from the current session. Existing GUI memory stays bounded at 48 surfaces. Originals are never changed.

Host Python/Pillow reference benchmark of 64 512×512 images: 445.608 ms cold decode versus 19.476 ms cached load, zero warm decodes (22.88×). This is not an RG280V timing claim. `benchmark-icon-cache.py` reproduces the reference measurement; physical navigation/boot timing remains required.

## Wallpaper selection

Settings → Display → Wallpaper is directly below Theme. Copy PNG/JPEG/BMP/TGA files to `Y2slay/wallpapers`; the persistent folder is created automatically. Choose with Up/Down and A, B returns. Default removes the custom selection; deleted files fall back gracefully. The preference is independent of themes. Images are aspect-preserving center-cropped to 320×240 in bounded conversion steps, with at most 16 processed backgrounds. Music need not restart. Existing bounds (8 MiB encoded, 4 megapixels) remain. Mock-SDL render: `previews/v1-foundation/wallpapers/selector.png`.

## Still unqualified

Battery driver exposes measured voltage/health without capacity/current counters. No fabricated percentage or uncalibrated curve is enabled. Physical charging/discharging/calibration data is still required. RC1.11 cannot be transferred through the 32 MiB upload tool and is not on GitHub main; the owner approved adding it manually after compiling through a checked offline installer. It must not be described as integrated until supplied and validated. Existing pet lifecycle/clock fixes remain in Core. Permanent versioned firmware/pet installers and their trial/rollback validation are in progress; this document does not claim those unfinished gates passed.
