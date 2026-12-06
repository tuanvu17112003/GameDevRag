---
doc_id: pb_quest_state_machine_and_dialogue
title: "Quest State Machine, Ink/Yarn Dialogue & Faction Percepts (Unity 6000.3)"
domain: rpg_systems
subtopics: [quest, dialogue, ink, yarn_spinner, faction, npc]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gd_07_quest_narrative_pacing_and_npc_worldbuilding, cur_gbr_06_thin_topics_deepening, cur_ul_08_rpg_systems_inventory_dialogue_quests_save]
sources:
  - "GameDocs 07; GameBuildRAG Synthesis 06; Ink & Yarn Spinner Docs"
starting_numbers:
  max_dialogue_lines_per_box: 3
  max_chars_per_dialogue_box: 180
  typewriter_cps: 45
---

## Bài toán & Bối cảnh
Viết hệ thống nhiệm vụ bằng một loạt cờ boolean rời rạc (`talkedToElder`, `killedBoss`) khiến quest bị kẹt vĩnh viễn nếu người chơi lỡ dọn hang động trước khi nói chuyện với NPC; còn hộp thoại đóng băng ở `Time.timeScale = 0` khi game đang pause.

## Mẫu thiết kế chuẩn (Pattern: Plain C# Quest Graph + Ink/Yarn Integration + Unscaled Typewriter)
- **Quest State Machine chịu được thứ tự ngược (`Out-of-order Resilient`):** Mỗi `QuestSO` gồm các bước `QuestStage` (`NotStarted`, `InProgress`, `ReadyToTurnIn`, `Completed`, `Failed`). Hệ thống lắng nghe Event (`OnEnemyKilled`, `OnItemCollected`, `OnAreaEntered`) — ngay cả khi người chơi nhặt đồ nhiệm vụ trước lúc nhận quest, stage kiểm tra túi đồ/trạng thái thế giới tự động nhảy thẳng sang `ReadyToTurnIn`.
- **Dialogue bằng `Ink` hoặc `Yarn Spinner` + Typewriter dùng `unscaledDeltaTime`:** Không tự chế parser hội thoại rẽ nhánh phức tạp bằng CSV; dùng **Ink** (nhẹ, linh hoạt cho logic rẽ nhánh dày đặc) hoặc **Yarn Spinner** (tích hợp sẵn `Unity Localization` String Table). Luôn dùng `Time.unscaledDeltaTime` / `WaitForSecondsRealtime` cho hiệu ứng gõ chữ (typewriter) để không bị đóng băng khi game đặt `Time.timeScale = 0`.
- **Faction Fame/Infamy tách đôi + Percept Log:** Không gộp danh tiếng vào 1 thanh duy nhất `-100..+100` (vì hành động thiện không nên xóa sạch tội ác đã phạm). Giữ 2 trục `Fame` & `Infamy` + log chứng kiến (`actor, target, delta, witnesses`) chỉ lan truyền khi có nhân chứng nhìn thấy.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Người chơi dọn sạch dungeon trước khi gặp NPC nhận quest dẫn tới không trả được nhiệm vụ | Kiểm tra điều kiện bằng chuỗi cờ boolean tuyến tính `if (talked && killedAfterTalk)` | Khi mở hội thoại nhận quest, kiểm tra ngay các điều kiện thế giới/túi đồ đã thỏa từ trước để nhảy thẳng sang `ReadyToTurnIn` |
| Hộp thoại bị đơ đứng chữ khi vừa pause game | Coroutine typewriter dùng `WaitForSeconds` hoặc `Time.deltaTime` dưới `Time.timeScale = 0` | Dùng `WaitForSecondsRealtime` và `Time.unscaledDeltaTime` trong mọi UI dialogue |
| Người chơi bấm qua nhanh toàn bộ hội thoại rồi không biết phải đi đâu | Nhồi manh mối quan trọng vào đoạn văn 6 dòng dài ngoằng | Giới hạn mỗi khung thoại `1–3` dòng (`<= 180` ký tự) và đồng bộ ngay mục tiêu ngắn gọn vào Quest Journal |

## Thông số khởi điểm & Kiểm chứng
- `typewriter_cps = 45` ký tự/giây, bấm Confirm lần 1 hiện hết dòng hiện tại, bấm lần 2 sang câu tiếp.
- **Tiêu chí test:** Unit test đánh boss nhiệm vụ **trước** khi nói chuyện với NPC giao quest — khi nói chuyện xong phải chuyển ngay sang `ReadyToTurnIn` không kẹt.
