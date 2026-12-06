---
doc_id: pb_companion_follower_and_pet_ai
title: "Companion & Follower AI: Non-Blocking Movement & Catch-Up (Unity 6000.3)"
domain: ai_navigation
subtopics: [companion, follower, pathfinding, rubberbanding, layer_collision]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_18_ai_movement_world_cycles, cur_gd_16_enemy_ai_behavior_choreography_and_companions]
sources:
  - "GameBuildRAG Synthesis 18; GameDocs 16; UnityLessonDocs Day-0 Matrix"
starting_numbers:
  follow_stop_distance: 1.6
  follow_resume_distance: 2.3
  teleport_catchup_distance: 12.0
---

## Bài toán & Bối cảnh
NPC đi theo (Companion/Pet) trong game Top-Down thường mắc 3 lỗi khó chịu nhất: đứng chắn cửa ra vào làm người chơi kẹt trong phòng, bị vướng lại phía sau bức tường mãi không ra nổi, hoặc giành hết mục tiêu làm người chơi mất cảm giác tự chiến đấu.

## Mẫu thiết kế chuẩn (Pattern: Non-Colliding Layer + Breadcrumb / Teleport Catch-Up)
- **Không va chạm với chân Player:** Đặt Companion lên Physics2D Layer `CompanionFoot` (bỏ chọn va chạm với `PlayerFoot`, chỉ va chạm tường `Walls_Solid` — hoặc cho phép bay nhẹ qua hố nếu là pet bay).
- **Bám theo kiểu Hysteresis + Breadcrumb Trail:** Đi theo điểm sau lưng người chơi ở khoảng dừng `1.6U` (chỉ chạy lại khi xa `> 2.3U` để tránh giật chân tại chỗ). Lưu hàng đợi tọa độ an toàn gần nhất Player vừa đi qua (`breadcrumb trail`) để Companion đi men theo góc tường thay vì đâm thẳng vào vách.
- **Teleport Catch-Up:** Nếu khoảng cách tới Player vượt `12.0U` (hoặc ngay sau khi qua cửa/warp), đặt lại vị trí Companion về ô trống gần Player (kiểm tra bằng `Physics2D.OverlapCircle` không trùng tường).
- **Hỗ trợ không cướp spotlight:** Cho Companion chuyên hỗ trợ (nhặt vật phẩm, đánh dấu bí mật, buff/chỉ mục tiêu, gây sát thương phụ nhỏ) thay vì dọn sạch quái thay người chơi.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Companion chặn kín hành lang 2 ô khiến Player không quay ra được | `Companion` và `PlayerFoot` va chạm nhau trên cùng Layer | Tách `CompanionFoot` khỏi `PlayerFoot` trong Layer Collision Matrix |
| Companion tụt lại sau tường vĩnh viễn khi Player đi nhanh hoặc dash | Chỉ dùng `MoveTowards(player.pos)` đường thẳng | Bám theo `breadcrumb` các điểm đi qua gần nhất của Player + tự dịch chuyển về gần Player khi khoảng cách `> 12U` |
| Nhiệm vụ hộ tống (Escort) thất bại oan vì NPC đi chậm hơn Player và chết giữa bẫy | Tốc độ NPC thấp hơn Player và có lượng máu mong manh | Khớp tốc độ chạy NPC `>=` tốc độ Player, tăng tốc bắt kịp khi tụt sau, và miễn nhiễm bẫy môi trường trừ phân đoạn phòng thủ chủ đích |

## Thông số khởi điểm & Kiểm chứng
- `followStop = 1.6U`, `followResume = 2.3U`, `catchupTeleport = 12.0U`.
- **Tiêu chí test:** Chạy qua hành lang chữ U rộng 2 tile rồi quay đầu ngay — Companion không cản đường Player và tự bám kịp sau `<= 2s`.
