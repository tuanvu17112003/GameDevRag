---
doc_id: pb_boss_design_phases_and_telegraphs
title: "Boss Design: Phases, Telegraph Budgeting & Fair Attacks (Unity 6000.3)"
domain: ai_navigation
subtopics: [boss, enemy_boss_design, phase_transition, telegraph, recovery_window]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_10_enemy_boss_design, ev_gd_designdoc_multiple_phase_boss_fight]
sources:
  - "GameBuildRAG Synthesis 10 (Enemy & Boss Design); Design Doc; Dreamscaper GDC"
starting_numbers:
  telegraph_light_ms: 400
  telegraph_heavy_ms: 800
  recovery_window_sec: 1.1
  phase_transition_safe_sec: 1.25
  boss_hp_hits_target: 30
---

## Bài toán & Bối cảnh
Thiết kế Boss trong game 2D Top-Down rất dễ rơi vào hai thái cực: hoặc chỉ là "cục thịt nhiều máu" spam đúng 1 chiêu dễ bị đứng góc bắn tỉa, hoặc ra đòn quá nhanh / đọc input người chơi khiến trận đánh ức chế, chết vô lý.

## Mẫu thiết kế chuẩn (Pattern: Attack Pattern SO + Plain C# Phase Scheduler + Safe Transition)
- **Định nghĩa đòn đánh bằng dữ liệu (`BossAttackSO`):** Mỗi chiêu gồm 4 pha tường minh: `Windup/Telegraph` (báo hiệu hình + âm + vạch sàn), `Active` (hitbox/đạn), `Recovery` (cửa sổ hở sườn để người chơi phản công — *counterattack space*), và điều kiện khoảng cách (`minRange..maxRange`, `cooldown`).
- **Bộ chọn chiêu theo Phase & Khoảng cách (Plain C# Weighted Selector):** Không chọn thuần ngẫu nhiên (tránh lặp 1 chiêu 4 lần) và không input-reading gian lận. Dùng bộ đếm lặp + lọc theo cự ly (xa -> lao/bắn, gần -> chém/quét, áp sát quá lâu -> chiêu đẩy lùi).
- **Chuyển Phase an toàn (`PhaseTransitionState`):** Khi HP tụt qua ngưỡng (`65%`, `30%`), tắt contact damage tạm thời, phát shockwave đẩy lùi nhẹ hoặc nhảy ra giữa phòng với `1.0–1.5s` bất tử/báo hiệu rõ trước khi kích hoạt bộ chiêu Phase mới.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Người chơi bị mất máu ngay trong lúc Boss gầm chuyển Phase | Để `contactDamage` hoặc hitbox cũ bật suốt thời gian animation chuyển Phase | Tắt hitbox/contact damage khi vào `PhaseTransition`, đẩy giãn khoảng cách an toàn `1.0–1.5s` trước chiêu mới |
| Boss bị coi là "ăn gian" vì cứ hễ bấm hồi máu/bắn là Boss lập tức né hoặc đâm | Dùng trực tiếp input button của Player để kích phản đòn tức thì | Dùng khoảng cách, timer, và xác suất phản ứng có wind-up đọc được (`>= 400ms`) |
| Đánh Boss mất 5 phút chán ngắt hoặc chết sau 3 giây | Không khóa `Hits-To-Kill` và thiếu cửa sổ `Recovery` cho người chơi vào đánh | Thiết kế Boss chịu khoảng `25–45` đòn đánh thường và chừa rõ `0.8–1.4s` hở sườn sau các đòn nặng |
| Phải đi bộ 2 phút xuyên 5 phòng quái mỗi lần chết ở Boss | Đặt checkpoint quá xa cửa phòng Boss | Đặt điểm hồi sinh/cửa tắt ngay trước cửa phòng Boss |

## Thông số khởi điểm & Kiểm chứng
- Đòn thường: wind-up `350–500ms`; đòn nặng/AOE toàn sàn: wind-up `700–1000ms` kèm vùng cảnh báo rõ trên mặt đất.
- **Tiêu chí test:** Quan sát người chơi mới lần đầu gặp Boss — sau `2–3` lần thử phải tự đọc ra được dấu hiệu từng chiêu và biết lúc nào được lao vào đánh.
