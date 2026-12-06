---
doc_id: pb_steamworks_deck_verified_and_launch
title: "Steamworks.NET, Steam Deck Verified & Content Disclosure (Unity 6000.3)"
domain: production_shipping
subtopics: [steamworks, steam_deck, steam_input, content_survey, ai_disclosure, wishlist]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_15_gap_deepening, cur_gbr_20_platform_accessibility, cur_gbr_05_industry_and_business]
sources:
  - "Steamworks Docs: Steam Deck Verified, Content Survey (AI Disclosure), ISteamInput; GameBuildRAG Synthesis 05 & 20"
starting_numbers:
  deck_resolution_w: 1280
  deck_resolution_h: 800
  deck_min_font_px: 12
  deck_target_fps: 60
  next_fest_demo_min_wishlists: 7000
---

## Bài toán & Bối cảnh
Khi đưa game 2D Top-Down Unity lên Steam, nhiều studio indie bị đánh trượt Steam Deck Verified chỉ vì thiếu bàn phím ảo khi nhập tên nhân vật, font chữ dưới 9px, quên khai báo AI Content Survey theo chuẩn cập nhật mới, hoặc dùng sai depot/tax/Steam Cloud dẫn tới mất save người chơi giữa PC và Steam Deck.

## Mẫu thiết kế chuẩn (Pattern: Steamworks Adapter + Deck-First UX + Launch Funnel)
- **Tích hợp `Steamworks.NET` sau lớp Abstraction (`IPlatformService`):** Khởi tạo `SteamAPI.Init()` ở `_Boot`, tách `AchievementService` và `CloudStorage` sau interface để bản build test/DRM-free không bị phụ thuộc cứng vào Steam client đang chạy.
- **Checklist Steam Deck / Handheld Compatible từ thiết kế đầu:**
  1. Hỗ trợ mặc định độ phân giải `1280×800` (`16:10`) không cắt mất rìa HUD.
  2. Điều khiển hoàn toàn bằng Tay cầm ngay từ Menu chính (không bắt buộc dùng chuột/trackpad), hiển thị đúng glyph tay cầm (`ISteamInput` / Input System).
  3. Kích hoạt `SteamUtils.ShowFloatingGamepadTextInput(...)` tự động bất cứ khi nào chọn ô nhập tên (`TMP_InputField`).
  4. Cỡ chữ hiển thị tối thiểu `>= 9px` (khuyến nghị **`>= 12px`** thực tế ở `800p`).
- **Pháp lý & Content Survey:** Khai báo trung thực mục **Generative AI** (*Pre-Generated* nếu dùng asset tạo bằng AI xuất hiện trong game/marketing; *Live-Generated* nếu có sinh runtime + guardrails), kèm phân loại độ tuổi (bao gồm bảng câu hỏi Đức để tránh bị ẩn store page tại Đức).
- **Kênh ra mắt Steam:** Store page rõ thể loại & capsule chuyên nghiệp -> mở Playtest/Demo thu wishlist -> tham gia **Steam Next Fest** khi đã có đà wishlist và demo ổn định.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Game bị đánh dấu `Unsupported/Playable` trên Steam Deck dù chạy 60 FPS | Không có hỗ trợ controller từ màn menu, chữ quá nhỏ `< 9px`, hoặc nhập tên nhân vật mà không gọi bàn phím ảo | Thiết kế `UIManager` focus tay cầm từ đầu, giữ chữ `>= 12px @ 800p` và gọi `ShowFloatingGamepadTextInput` |
| Game bỗng bị ẩn khỏi cửa hàng Steam tại thị trường Đức | Quên điền đầy đủ bản khai báo phân loại độ tuổi (Age Rating Content Survey) | Hoàn tất Age Rating Survey và Content Survey trong Steamworks Partner trước khi công khai trang |
| Lưu file save vào `Registry`/`PlayerPrefs` khiến Steam Cloud đồng bộ hỏng hoặc không sang Deck được | Dùng Steam Auto-Cloud sai thư mục theo OS (Windows vs SteamOS Proton) | Lưu file JSON vào `Application.persistentDataPath` và khai báo đúng Root Override tương ứng giữa Windows và Proton/Linux |

## Thông số khởi điểm & Kiểm chứng
- Đọc kỹ `Steam Deck Compatibility Checklist` tại `partner.steamgames.com/doc/steamdeck/recommendations` trước mốc Beta 1 tháng.
- **Tiêu chí test:** Cắm tay cầm rút chuột chơi thử trọn vẹn từ lúc mở game → tạo file save nhập tên → đánh xong 1 dungeon → thoát game không chạm chuột/bàn phím lần nào.
