---
doc_id: pb_profiling_memory_and_unit_tests
title: "Profiling, Memory, Addressables & Automated NUnit Tests (Unity 6000.3)"
domain: production_shipping
subtopics: [profiler, memory_profiler, frame_debugger, addressables, test_framework, texture_compression]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_14_performance_profiling_memory_builds_and_testing, cur_gbr_19_production_ops]
sources:
  - "Unity 6000.3 Manual: Profiler, Memory Profiler 1.1, Frame Debugger, Addressables 2.10, Test Framework"
starting_numbers:
  target_frame_budget_60fps_ms: 16.6
  target_frame_budget_120fps_ms: 8.3
  max_draw_calls_2d_indie_warning: 250
---

## Bài toán & Bối cảnh
Dự án Unity thường chậm dần do 3 nguyên nhân ẩn: lưu hàng trăm sprite/âm thanh vào `Resources/` làm phình file cài và treo màn hình khởi động; đoán mò chỗ giật lag thay vì đo bằng Profiler; và không có unit test khiến sửa 1 công thức sát thương làm hỏng luôn cả save/inventory.

## Mẫu thiết kế chuẩn (Pattern: Measure-First + Addressables/Direct Refs + EditMode Plain C# Tests)
- **Không dùng `Resources/` cho kho tài nguyên lớn:**
  - *Game indie nhỏ–vừa:* Dùng reference trực tiếp trong `ScriptableObject` Registry (`ItemDatabaseSO`, `EnemyDatabaseSO`) hoặc `SpriteAtlas`.
  - *Thế giới lớn / DLC / nhiều biome:* Dùng **`Addressables` (`com.unity.addressables`)** tổ chức theo Groups/Labels (theo từng màn/biome), luôn đi cặp `LoadAssetAsync` ↔ `Release()` khi dỡ cảnh.
- **Đo đúng bệnh bằng 3 công cụ gốc của Unity `6000.3`:**
  1. **Unity Profiler** (trên bản **Development Build** thật, không chỉ đo trong Editor vì Editor overhead làm sai lệch): tách CPU Bound (`GC.Alloc`, `Physics2D`, `Scripts`) vs GPU Bound.
  2. **Memory Profiler (`com.unity.memoryprofiler`)**: chụp snapshot trước/sau khi đổi 5 scene để tìm texture hoặc Material leak chưa giải phóng.
  3. **Frame Debugger / RenderDoc**: kiểm tra xem `SpriteRenderer` có đang bị phá SRP Batching do đổi material riêng lẻ hay quên đóng `SpriteAtlas` không.
- **Kiểm thử tự động NUnit (`Game.Tests`):** Do đã tách logic tính sát thương, Inventory, Cooldown, Quest, Dungeon Reachability ra **Plain C#** ở `Game.Core`, toàn bộ suite chạy trong **EditMode Test Runner** chỉ mất `< 1 giây` mà không cần khởi động scene.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Game mở lên bị treo đứng đen màn hình 5–10 giây và file build nặng bất thường | Dồn toàn bộ asset/prefab/audio vào thư mục `Resources/` | Chuyển sang `ScriptableObject` registry chọn lọc hoặc `Addressables` theo biome/scene |
| Đo Profiler ngay trong Unity Editor thấy `EditorLoop` ngốn 70% rồi tối ưu nhầm chỗ | Đo hiệu năng bằng Editor Play Mode thay vì **Build Development** chạy độc lập | Luôn nối Profiler vào bản Build (`Development Build` + `Autoconnect Profiler`) khi đo frame budget |
| Nạp bằng `Addressables.LoadAssetAsync` lâu dần gây tràn RAM | Quên gọi `Addressables.Release(handle)` khi đóng UI hoặc rời màn chơi | Đóng gói loader thành wrapper giữ `AsyncOperationHandle` và giải phóng đối xứng ở `OnDestroy` |

## Thông số khởi điểm & Kiểm chứng
- Ngưỡng mục tiêu trên cấu hình tối thiểu: CPU+GPU frame time `<= 12ms` (giữ biên an toàn cho `16.6ms` @ 60fps).
- **Tiêu chí test:** Chạy toàn bộ EditMode tests bằng CLI/Editor pass 100%; chụp Memory Snapshot qua 3 vòng chuyển dungeon vào/ra thị trấn — RAM texture/material không tăng tích lũy.
