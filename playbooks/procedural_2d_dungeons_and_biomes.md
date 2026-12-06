---
doc_id: pb_procedural_2d_dungeons_and_biomes
title: "Procedural & Hybrid 2D Dungeon Generation + Biomes (Unity 6000.3)"
domain: level_world_design
subtopics: [procedural_generation, random_walk, bsp, wfc, biome, reachability]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gd_14_procedural_and_hybrid_2d_map_dungeon_generation, cur_ul_06_procedural_generation_worlds, ev_gd_web_deadcells_hybrid]
sources:
  - "Dead Cells Hybrid Level Architecture; SunnyValley Procedural Dungeon; Red Blob Games; Boris the Brave (WFC)"
starting_numbers:
  room_min_w: 11
  room_min_h: 9
  corridor_width_tiles: 3
  max_generation_retries: 10
---

## Bài toán & Bối cảnh
Thuật toán sinh ngẫu nhiên thuần túy (`Random Walk`, `BSP`) thường tạo ra bản đồ vô hồn hoặc hành lang cụt không tới được phòng Boss; ngược lại thiết kế tay hoàn toàn lại không đủ giá trị chơi lại cho game roguelite/dungeon crawler.

## Mẫu thiết kế chuẩn (Pattern: Plain C# Grid Generator -> Reachability Gate -> Tilemap Batch)
- **Ưu tiên mô hình Lai (Hybrid Handcrafted + Procedural kiểu *Dead Cells*):**
  1. Sinh **khung xương đồ thị** ở tầng Plain C# (Start → Combat → Treasure/Shop → Elite → Boss) với độ dài nhánh có kiểm soát.
  2. Điền các **mẫu phòng dựng tay** (Room Prefabs / LDtk chunks có gài sẵn bẫy, độ cao, cover, cửa Bắc/Nam/Đông/Tây) khớp với cổng nối của đồ thị.
- **Nếu sinh ô lưới thuần (`Random Walk / Corridors-First / BSP`):** Chạy 100% logic trên mảng 2D `int[,]` trong Plain C# (dùng `System.Random(seed)` để tái lập lại seed khi debug), bảo đảm hành lang rộng `>= 3` ô, rồi mới đẩy một lần vào Unity `Tilemap.SetTilesBlock(...)`.
- **Cổng kiểm tra thông đường bắt buộc (`Reachability Gate`):** Sau mỗi lần sinh grid, chạy Flood Fill / BFS từ `SpawnTile` đến mọi `Door` và `BossRoom`. Nếu không nối thông hoặc số ô đi được dưới ngưỡng -> hủy grid và sinh lại (`max_retries = 10`).
- **Biome có bản sắc riêng:** Mỗi biome không chỉ đổi màu cỏ mà phải định nghĩa lại: 1 quy tắc địa hình/bẫy riêng (băng trơn, đầm lầy làm chậm, dung nham), bộ cover riêng, và cặp màu tương phản nền/nhân vật.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Sinh ra dungeon có phòng kho báu bị bịt kín không đi vào được | Quên chạy thuật toán kiểm tra thông đường sau bước đục tường/nối hành lang | Luôn chạy BFS/Flood Fill từ Start; tự động đục hành lang nối các vùng cô lập hoặc thử lại với seed mới |
| Màn chơi ngẫu nhiên bị bug không thể tái lập để sửa | Dùng `UnityEngine.Random` rải rác không lưu `seed` | Dùng `System.Random(seed)` độc lập trong Plain C# generator và in `seed` ra log khi có lỗi |
| Giật lag khung hình khi người chơi đi tới rìa thế giới vô tận | Gọi `SetTile` từng ô và chạy `BuildNavMesh` lại toàn map mỗi bước | Chia chunk (ví dụ `16×16` ô), cache grid và nạp/xóa theo vùng quanh camera bằng `SetTilesBlock` |

## Thông số khởi điểm & Kiểm chứng
- Room tối thiểu `11×9` tiles; hành lang nối phòng rộng `3` tiles.
- **Tiêu chí test:** Viết NUnit EditMode test chạy sinh `100` seed liên tiếp (`seed = 0..99`) — **100/100** bản đồ phải đạt `FloodFill(Spawn) reaches Boss == true` và thời gian sinh trung bình `< 15ms`.
