---
doc_id: pb_rule_tiles_ldtk_tiled_pipeline
title: "Rule Tiles, LDtk / Tiled & 2D Map Assembly Pipeline (Unity 6000.3)"
domain: camera_tilemap_sorting
subtopics: [rule_tile, animated_tile, tile_palette, ldtk, tiled, dual_grid]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_22_asset_methods, cur_gd_12_tileset_architecture_autotiling_and_2d_map_assembly]
sources:
  - "Unity Package com.unity.2d.tilemap.extras Manual: RuleTile, AnimatedTile"
  - "LDtk & LDtkToUnity Documentation; GameDocs 12_tileset_architecture"
starting_numbers:
  tile_size_px: 16
  max_tilemap_layers: 7
---

## Bài toán & Bối cảnh
Vẽ tay hàng nghìn ô góc tường/bờ nước trên Tilemap tốn hàng giờ và dễ sai cạnh nối. Ngoài ra team cần chọn đúng công cụ dựng map (Unity Tile Palette + RuleTile vs **LDtk** vs **Tiled**) và chia lớp Tilemap hợp lý để Y-sorting, collider và bóng đổ hoạt động trơn tru.

## Mẫu thiết kế chuẩn (Pattern: Layered Tilemaps + RuleTile / LDtk Importer)
- **Kiến trúc 5–7 lớp Tilemap chuẩn Top-Down:**
  1. `TM_Ground_Base` (nền đất/cỏ không collider)
  2. `TM_Ground_Transition` (đường mòn, bờ nước dùng Wang-16/Dual-Grid)
  3. `TM_Pit_Water` (`TilemapCollider2D` + `CompositeCollider2D` trên layer `Pit_Water` — chặn đi, cho đạn bay qua)
  4. `TM_Walls_Collision` (`TilemapCollider2D` + `CompositeCollider2D` trên layer `Walls_Solid`)
  5. `TM_Props_Ground` (thảm/đá phẳng dưới chân)
  6. `TM_Overhead` (tán cây/mái vòm đặt Sorting Layer cao hơn Player)
- **Ma trận chọn công cụ dựng Map:**
  - **Unity Tile Palette + `RuleTile` (`com.unity.2d.tilemap.extras`):** Dùng khi muốn chỉnh sửa trực tiếp trong Unity Editor, kết hợp nhanh với Prefab Brush (rương, đuốc, bẫy) và `CompositeCollider2D`.
  - **LDtk + `LDtkToUnity`:** Dùng cho game nhiều phòng nối nhau (Metroidvania/Zelda world grid), hỗ trợ Dual-Grid/IntGrid auto-layer cực nhanh và export Entity markers (vị trí spawn quái/cửa) thẳng sang Unity Prefab.
  - **Tiled (`.tmx`):** Hợp khi team có level designer dùng công cụ ngoài Unity hoặc làm Isometric/Hexagonal phức tạp.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Lối đi rộng 1 ô hoặc góc trong tường bị vỡ hình khi dùng RuleTile 16 ô | Thiếu rule cho tổ hợp 47 mẫu (Blob-47) hoặc thứ tự rule trong RuleTile bị xếp sai | Sắp xếp các rule đặc hiệu (nhiều điều kiện xanh/đỏ nhất) lên **trên cùng** danh sách RuleTile, hoặc chuyển sang kỹ thuật **Dual-Grid** (chỉ 15/16 tile) |
| Gọi `tilemap.SetTile(...)` hàng loạt làm sụt FPS khi sinh map | Cập nhật từng ô lẻ kích hoạt rebuild renderer/collider liên tục | Dùng `tilemap.SetTilesBlock(bounds, tileArray)` để cập nhật hàng loạt trong một batch duy nhất |
| Nền đất bị lộ lưới lặp đi lặp lại trông giả | Đặt điểm nhấn chói (hoa sáng/đá đậm) nằm trong ô base tile lặp lại | Giữ base tile đồng đều 90% về giá trị màu; dồn hoa/đá sang `Random` / `Weighted` tile biến thể tỉ lệ 5–15% |
| Bóng đổ `Light 2D` cắt ngang cả mái tường trông xấu | Đặt `ShadowCaster2D` trùm hết cả chiều cao tường 3/4 | Chỉ đặt chân `ShadowCaster2D` ở vùng chân tường tiếp đất để giữ phần mặt tiền tường được chiếu sáng đẹp |

## Thông số khởi điểm & Kiểm chứng
- Quy ước PPU khớp 1:1 với kích thước tile (`16px` tile -> `PPU = 16`, 1 Unity Unit = 1 tile).
- **Tiêu chí test:** Vẽ một phòng chữ L có lối đi 1 ô và 2 ô bằng `RuleTile`, không xuất hiện cạnh hở; kiểm tra `CompositeCollider2D` ghép kín thành một đường viền mượt không còn đường cắt giữa các ô vuông.
