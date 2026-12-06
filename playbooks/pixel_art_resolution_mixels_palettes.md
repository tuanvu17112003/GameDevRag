---
doc_id: pb_pixel_art_resolution_mixels_palettes
title: "Pixel Art Foundations: Virtual Resolution, Zero-Mixels & Hue-Shifted Palettes"
domain: pixel_art_pipeline
subtopics: [pixel_art, mixels, hue_shifting, pillow_shading, hex_palette, figure_ground]
engine_scope: aseprite
unity_version: "agnostic"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_pd_00_master_pixel_art_pipeline_and_resolution, cur_pd_01_pixel_fundamentals_lines_clusters_and_aa, cur_pd_02_color_theory_palettes_and_hue_shifting, cur_pd_12_ready_hex_palettes_and_color_ramps]
sources:
  - "PixelDrawDocs 00, 01, 02, 12; Slynyrd; Derek Yu; Brandon James Greer; Endesga 32 / DawnBringer 32"
starting_numbers:
  virtual_res_w: 320
  virtual_res_h: 180
  base_tile_px: 16
  ground_max_saturation_pct: 45
  actor_min_value_contrast_pct: 20
---

## Bài toán & Bối cảnh
Game pixel art trông "rẻ tiền" hoặc lộn xộn dù từng sprite vẽ riêng vẫn đẹp thường bắt nguồn từ 3 lỗi: kích thước pixel không đồng nhất (**Mixels**), đổ bóng tỏa tròn từ viền vào giữa (**Pillow Shading**), và nền đất quá rực làm nhân vật/đạn bị chìm nghỉm.

## Mẫu thiết kế chuẩn (Pattern: Locked Virtual Grid + Hue-Shifted Ramps + Figure-Ground Separation)
- **Khóa 1 độ phân giải ảo (`Virtual Resolution`) & tỷ lệ `1:1`:** Chọn `320×180` (6x -> `1080p`), `384×216` (5x), hoặc `480×270` (4x). Mọi tile (`16×16` hoặc `32×32`), nhân vật, VFX, font pixel đều phải cùng mật độ pixel `1x`, **tuyệt đối không** trộn font TrueType HD mịn hoặc phóng `1.5x` cho một prop riêng lẻ.
- **Kỹ thuật Cluster & Ánh sáng định hướng:** Chọn 1 hướng sáng chung (góc `11 giờ` trên-trái hoặc `12 giờ` từ trên xuống), điêu khắc cụm pixel (*clusters*) theo khối 3D thay vì viền sáng đều quanh chu vi (**Pillow Shading**). Xóa các pixel cầu nối hình chữ L `2×2` (**doubles**) và chỉ đặt AA thủ công bên trong hình, giữ viền ngoài `100%` alpha `255` hoặc `0`.
- **Hue Shifting & Phân cấp Nền–Nhân vật (`Figure-Ground`):** Khi đi về vùng sáng, dịch Hue `+10°–20°` về phía Vàng ấm; khi vào vùng tối, dịch Hue về Tím/Chàm/Xanh lạnh — không bao giờ kéo thẳng đen/trắng. Giữ nền đất độ bão hòa thấp (`20–45%`, chênh sáng hẹp `5–10%`, **không viền đen**), để dành độ tương phản cao và **Selective Outlining (`sel-out`)** cho nhân vật, đạn và vật tương tác.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Game trông lộn xộn, thô kệch vì hạt VFX/font nét mịn nằm cạnh gạch to ("Mixels") | Trộn sprite khác độ phân giải hoặc scale lẻ `1.5x` và xoay góc thực trên màn `1080p` | Khóa 1 virtual resolution (`320×180` / `480×270`), dùng `PixelPerfectCamera`, vẽ sẵn góc xoay hoặc render qua RenderTexture độ phân giải gốc |
| Nhân vật/đạn bị chìm vào thảm cỏ hoặc gạch nền khi chiến đấu ("Squint Test Fail") | Tile nền dùng màu bão hòa cao `> 50%` và có viền đậm ngang ngửa nhân vật | Hạ bão hòa nền đất xuống `20–45%`, bỏ viền trên sàn, tăng tương phản sáng/viền màu cho nhân vật & đạn |
| Bóng đổ trông xám xịt bẩn thỉu và vùng sáng bị bết trắng ("Straight Ramp") | Chỉ tăng/giảm độ sáng `Value` hoặc phủ lớp đen `50% alpha` lên màu gốc | Áp dụng **Hue Shifting** xoay sắc về xanh/tím ở vùng tối và vàng ấm ở vùng sáng |
| Sprite phồng dẹt như bóng bay thiếu khối ("Pillow Shading" & "Banding") | Tô bóng đồng tâm bám sát theo viền ngoài sprite | Khóa một nguồn sáng định hướng (11h/12h) và phá dải băng `1px` song song viền thành các cụm khối 3D |

## Thông số khởi điểm & Kiểm chứng
- Palette khởi điểm khuyên dùng: **Endesga 32** hoặc **DawnBringer 32** (`<= 32–64` màu có hue-shift).
- **Tiêu chí test:** Chuyển ảnh screenshot cảnh game sang **thang xám (grayscale)** và nheo mắt — người chơi phải nhận ra ngay lập tức nhân vật, kẻ địch, đạn và lối đi trong `0.2s`.
