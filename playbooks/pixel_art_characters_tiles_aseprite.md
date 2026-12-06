---
doc_id: pb_pixel_art_characters_tiles_aseprite
title: "Pixel Art 3/4 Top-Down Characters, Autotiles & Aseprite-Unity Export"
domain: pixel_art_pipeline
subtopics: [topdown_perspective, walk_cycle, smear_frame, blob47, dual_grid, aseprite_importer, extrude]
engine_scope: aseprite
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_pd_03_topdown_perspective_proportion_and_silhouettes, cur_pd_04_topdown_tilesets_autotiling_and_environments, cur_pd_06_animation_principles_and_topdown_cycles, cur_pd_07_combat_actions_smears_and_pixel_vfx, cur_pd_08_pixel_ui_icons_aseprite_and_engine_pipeline]
sources:
  - "PixelDrawDocs 03, 04, 06, 07, 08; AdamCYounis; Saint11; Unity 2D Aseprite Importer"
starting_numbers:
  topdown_front_face_ratio: 0.6
  walk_cycle_frames: 4
  run_cycle_frames: 6
  smear_frame_duration_ms: 50
  idle_hold_duration_ms: 220
  tile_extrude_margin_px: 1
---

## Bài toán & Bối cảnh
Trong pixel art 2D Top-Down 3/4, nhân vật hay gặp cảnh: mặt bẹt 2D như dán lên sàn 90 độ, đi bộ trông như trượt băng, vung kiếm thiếu lực, đổi hướng `Down -> Side -> Up` bị co chiều cao, và khi nhập vào Unity bị mờ nhòe hoặc lộ đường kẻ hở giữa các ô gạch.

## Mẫu thiết kế chuẩn (Pattern: 3/4 Oblique + Non-Uniform Timing + Aseprite Importer)
- **Phối cảnh 3/4 Top-Down Oblique thống nhất:** Mọi vật thể đứng (tường, vách đá, rương, nhân vật) chia nhất quán ~`35–45%` mặt đỉnh trên + `55–65%` mặt đứng phía trước, luôn có **contact shadow** hình elip dưới chân. Khóa guide ngang 1px (`chân`, `eo`, `vai`, `mắt`, `đỉnh đầu`) khi xoay 4/8 hướng.
- **Chu kỳ chuyển động & Thời gian không đều (`Non-Uniform ms`):**
  - *Walk/Run (`4/6/8` frames):* Tạo nhịp nhún dọc (`down 1px, down 1px, up 2px`), làm tối tay/chân phía sau 1 nấc màu để tách lớp.
  - *Attack & Smear:* Giữ pose chuẩn bị (`Anticipation 100–200ms`), vung kiếm **Smear frame cực nhanh (`1–2` frame ở `50ms`)**, và giữ `Follow-Through` (`120–250ms`) — không bao giờ giữ Smear frame quá `80ms`.
- **Autotile sạch cạnh:** Dùng **Wang-16** cho chuyển tiếp nền cỏ/đất; dùng **Blob-47** hoặc **Dual-Grid (15 ô lệch nửa bước)** cho tường, vách đá, sông suối và đường rộng 1 ô.
- **Pipeline xuất vào Unity `6000.3`:** Nhập thẳng file `.ase`/`.aseprite` qua **`com.unity.2d.aseprite`**, ép Preset `Filter Mode = Point`, `Compression = None`, `Mip Maps = Off`, pivot `(0.5, 0.0)`, và pack tileset với **`1px` extrude viền** (hoặc `SpriteAtlas` có Alpha Dilation).

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Nhân vật đứng 4 hướng trông cao thấp lệch nhau hoặc trượt chân tại chỗ | Vẽ từng hướng rời không khóa đường gióng ngang và đặt timing mọi frame đều `100ms` | Khóa guide ngang `feet/shoulder/crown`, giữ nhịp `down-down-up` và thời lượng không đều (`220ms` nghỉ, `50ms` smear) |
| Đòn chém kiếm trông như cao su chảy ("melting rubber") | Vẽ vệt smear vào pha chuẩn bị hoặc giữ frame smear lâu `>= 120ms` | Chỉ đặt smear đúng pha đánh lướt (`<= 50ms`), giữ các pha trước/sau sắc nét |
| Nén file `.png` xuất `Trim` làm nhân vật nhảy vị trí lung tung giữa các frame | Cắt sát biên ảnh từng frame mà không giữ offset gốc hoặc dùng cell kích thước đều | Xuất frame kích thước ô cố định (vd `32×32`, `48×64`) hoặc dùng **Aseprite Importer** giữ nguyên pivot |
| Đường kẻ hở nhấp nháy giữa các tile dù đã set `Point` filter | Chưa extrude viền tile `1px` ra ngoài ô `16×16` -> `18×18` trong atlas | Bật padding/extrude `1px` cho mọi tile và tắt MSAA trên URP |

## Thông số khởi điểm & Kiểm chứng
- Kích thước nhân vật chibi/RPG rõ nét: `32×32`, `48×64`, hoặc `64×64`; tile gốc `16×16` hoặc `32×32`.
- **Tiêu chí test:** Import file `.aseprite` trực tiếp vào Unity `6000.3` — ảnh sắc cạnh tuyệt đối ở mọi mức zoom, pivot chân khớp đúng đường Y-sort, animation chém đánh lực rõ ràng.
