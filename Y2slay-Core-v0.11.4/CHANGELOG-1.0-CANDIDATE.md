# 1.0.0 experimental candidate

- Stream long AAC/ALAC M4B books through bounded MP4 windows instead of allocating
  the whole sample table. Native tests decoded start/middle/end of genuine
  695 MB AAC, 1.16 GB AAC and 755 MB ALAC books, including >1 GB packet offsets.
- Persist resized game-icon thumbnails; invalidate changed sources and bound
  disk/RAM usage. Host 64-icon benchmark: 445.6 ms cold, 19.5 ms warm (target
  speed still needs measurement).
- Add Settings → Display → Wallpaper directly below Theme, persistent custom
  selection and processed image caching, with PNG/JPEG crop-to-screen support.
- Add signed offline Core updates, candidate/test versions, compatibility and
  integrity checks, atomic slots, trial health, explicit rollback and immutable
  recovery. Tested actual Core UI launch from a verified 1.0.1 slot under mock
  SDL while preserving personal-file fixtures.
- Add checked post-flash pet installation: quiescent lifecycle validation,
  progress backups and interrupted-swap recovery. RC1.5 remains embedded;
  unavailable RC1.11 source is not claimed as integrated.
- Use Adam/SimpleMenu's voltage/design-range method when no real capacity
  counter exists. Show an explicitly estimated '~' percentage, smooth noisy
  readings and read USB external-power status. Invalid sensors retain voltage.

Preserved: native GB/GBC/GBA integration and four emulator shortcuts, music,
AAC/ALAC audiobooks/bookmarks, pet save ownership, artwork, Watch Mode,
Developer Link, MTP, recovery and a separate stock-kernel rescue build.

Not a stable 1.0 release. Hardware custom-kernel qualification, latest pet source,
battery/charging/low-charge acceptance, Mac transfer stability and long uptime
still require physical evidence. Display-off mode remains awake, not suspend.
