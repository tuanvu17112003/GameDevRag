---
doc_id: pb_topdown_level_metrics_and_dungeons
title: "Top-Down Spatial Metrics, Dungeon Flow & Anti-Softlock (Unity 6000.3)"
domain: level_world_design
subtopics: [level_layout, spatial_metrics, dungeon, lock_and_key, loop_back]
engine_scope: agnostic
unity_version: "agnostic"
render_pipeline: none
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gd_02_level_design_metrics_layout_and_dungeon_architecture, cur_gd_03_world_design_overworld_biomes_towns_and_exploration]
sources:
  - "The Level Design Book; GMTK Boss Keys; GameDocs 02_level_design_metrics"
starting_numbers:
  player_unit_tiles: 1
  min_corridor_width_units: 2.0
  standard_corridor_width_units: 3.5
  min_arena_tiles_w: 13
  min_arena_tiles_h: 9
  door_safe_entry_buffer_units: 3.0
  enemy_aggro_radius_units: 6.0
---

## Bài toán & Bối cảnh
Lỗi phổ biến nhất khi AI hoặc dev mới thiết kế màn chơi 2D Top-Down là hành lang quá chật khiến 1 con slime chặn kín đường, quái đứng sát cửa đánh người chơi ngay frame chuyển cảnh, hoặc tạo dungeon nhiều chìa khóa dẫn tới kẹt vĩnh viễn (**soft-lock**).

## Mẫu thiết kế chuẩn (Pattern: Spatial Metrics + Lock-Key Graph + Squeeze & Release)
- **Khóa đơn vị không gian (`1U` = chiều rộng chân nhân vật = 1 tile):**
  - Lối đi hẹp tối thiểu: `2.0U` (đi một chiều / tránh né hạn chế).
  - Hành lang chiến đấu chuẩn: `3.0–4.0U` (đủ chỗ lách qua quái hoặc né đạn).
  - Đấu trường combat: tối thiểu `13×9U` (vừa khung hình camera `320x180` ở PPU 16 hoặc có khoảng thở né đòn).
  - Vùng đệm an toàn cửa (`Safe Entry Buffer`): không đặt bẫy hay `aggro` quái trong bán kính `>= 3.0U` từ cửa vào phòng.
- **Đồ thị Dungeon chống Soft-Lock (`Lock-Key Dependency Graph`):** Biểu diễn phòng dưới dạng node và khóa/công tắc dưới dạng cạnh có hướng. Luôn giữ **loop-back circulation** (cổng mở một chiều hoặc đường tắt quay lại hub sau khi xong một nhánh) để người chơi không phải chạy bộ quay đầu qua 8 phòng trống.
- **Nhịp điệu `Squeeze & Release` + `Weenies`:** Xen kẽ phòng combat căng thẳng với phòng giải đố / lore / chest an toàn; mỗi ngã tư phải có một mốc thị giác nổi bật (tượng, đống lửa, kiến trúc khác màu) để định hướng.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Người chơi kẹt cứng trong dungeon vì hết chìa khóa nhỏ | Hai cửa khóa dùng chung 1 loại chìa tiêu hao, mà Cửa B lại khóa đúng căn phòng chứa Chìa 2 | Ràng buộc chìa tiêu hao chỉ mở cửa cùng nhánh, hoặc chừa chìa dự phòng / dùng công tắc vĩnh viễn cho cổng chính |
| Vừa bước qua cửa chuyển phòng đã ăn đạn chết ngay | Vùng aggro quái hoặc bẫy đặt sát trigger chuyển phòng | Giữ vùng đệm an toàn `>= 3.0U` quanh mọi cửa vào và khóa aggro quái bằng tầm nhìn trong khung camera |
| Quái bắn đạn từ ngoài màn hình không thấy cảnh báo | Bán kính aggro lớn hơn nửa chiều rộng camera Top-Down | Khóa tầm aggro (`5–7U`) nằm trong vùng camera nhìn thấy hoặc hiện mũi tên/âm thanh cảnh báo mép màn |
| Người chơi lạc đường ở ngã tư 4 hướng đối xứng | Tái sử dụng tile y hệt không có điểm mốc phân biệt | Đặt landmark độc bản ở mỗi nhánh và tạo chênh lệch ánh sáng/tương phản ở các lối ra |

## Thông số khởi điểm & Kiểm chứng
- Khoảng cách POI ngoài Overworld: cứ mỗi `10–20` giây di chuyển nên có 1 điểm thu hút thị giác (tàn tích, NPC, rương, tuần tra).
- **Tiêu chí test:** Chạy kiểm tra đồ thị Lock-Key bằng script BFS/DFS bảo đảm luôn tồn tại đường từ `Start` tới `Boss` bất kể thứ tự mở cửa; playtest người mới đi qua dungeon không bị lạc quá 30s hoặc chết ngay tại cửa phòng.
