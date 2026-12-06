---
doc_id: pb_localization_vietnamese_tmp_accessibility
title: "Vietnamese TMP Fonts, Localization 1.5 & Accessibility Toggles (Unity 6000.3)"
domain: ui_ux_localization
subtopics: [localization, textmeshprougui, vietnamese_charset, pseudo_localization, accessibility]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_15_gap_deepening, cur_gbr_20_platform_accessibility, cur_gbr_21_art_audio_animation_deep]
sources:
  - "Unity Localization 1.5 Manual; GameBuildRAG Raw Vietnamese TMP Charset & Synthesis 20/21; Game Accessibility Guidelines"
starting_numbers:
  tmp_atlas_size_px: 2048
  tmp_sampling_point_size: 48
  min_subtitle_bg_opacity: 0.7
---

## Bài toán & Bối cảnh
Game hỗ trợ tiếng Việt (hoặc đa ngôn ngữ) dùng `TextMeshPro` mặc định bị ô vuông mất dấu (`ế`, `ộ`, `ử`, `đ`), tràn khung nút bấm khi dịch sang tiếng Đức/Việt dài hơn tiếng Anh `30–40%`, và thiếu các tùy chọn tiếp cận cơ bản (phụ đề, độ tương phản, giảm rung màn hình).

## Mẫu thiết kế chuẩn (Pattern: TMP Vietnamese Font Asset + Localization 1.5 + XAG Toggles)
- **Font `TextMeshPro` hỗ trợ đầy đủ tiếng Việt:** Dùng font gốc có đủ khối Unicode tiếng Việt (`Latin Extended-A/B`, `Latin Extended Additional` dải `1EA0–1EFF` và `0102–01B0`, plus `0300–0309`), tạo bằng **Font Asset Creator** (`2048x2048`, `SDFAA`, sampling point `36–48px`) hoặc đặt `Dynamic` + `Fallback Font` cho ký tự hiếm.
- **Unity Localization `1.5` (`StringTable` + `Smart Strings`):** Lưu mọi chuỗi UI/Item/Quest vào `StringTableCollection` (không nối chuỗi thủ công kiểu `count + " gold"` vì thứ tự ngữ pháp các ngôn ngữ khác nhau — dùng **Smart Strings** `{count} vàng`).
- **Pseudo-Localization QA trước khi thuê dịch:** Bật `Pseudo-Locale` kéo dài chuỗi `+35%` kèm dấu phụ để tìm sớm mọi nút bấm/hộp thoại bị tràn chữ (`Overflow`).
- **Checklist Accessibility cốt lõi cho 2D Top-Down:**
  1. Tách thanh trượt `Screen Shake (0–100%)` và tắt Flash nhấp nháy gắt.
  2. Không phân biệt phe/trạng thái **chỉ bằng màu Đỏ vs Xanh lá** — luôn kèm hình dạng icon/viền/ký hiệu khác nhau.
  3. Phụ đề cho mọi thoại/âm thanh quan trọng (`>= 70%` nền tối mờ sau chữ).
  4. Cho phép rebind phím và giữ chế độ Toggle thay cho Hold (như giữ nút chạy/ngắm).

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Chữ tiếng Việt hiện ô vuông `□` hoặc tụt kích thước chữ chỗ có dấu | Dùng font `LiberationSans SDF` mặc định chỉ chứa dải ASCII cơ bản | Tạo `TMP_FontAsset` mới bao gồm dải Unicode tiếng Việt (`0020-00FF,0102-01B0,1EA0-1EFF`) và bật Atlas `2048x2048` |
| Chuỗi dịch tiếng Việt hoặc tiếng Đức bị cắt cụt mất nửa chữ trên nút | Thiết kế UI vừa khít đúng độ dài từ tiếng Anh ngắn (`"Play"`, `"Equip"`) | Bật `Pseudo-Localization` sớm, chừa biên nút tối thiểu `+30%` và dùng `Auto Size` có giới hạn min/max |
| Ghép câu đa ngôn ngữ sai ngữ pháp (`"You found 3 sword"`) | Nối chuỗi cứng bằng code C# thay vì định dạng mẫu theo ngôn ngữ | Dùng **Smart Strings** của `com.unity.localization` hoặc `string.Format` từ `StringTable` |

## Thông số khởi điểm & Kiểm chứng
- Bảng mã Unicode tiếng Việt cho TMP Custom Range: `0020-007E,00A0-00FF,0102-0111,0128-0129,0168-0169,01A0-01B0,1EA0-1EF9,2000-206F`.
- **Tiêu chí test:** Nhập chuỗi thử `"Tiếng Việt đủ dấu: Ắ Ằ Ẳ Ẵ Ặ Ế Ề Ể Ễ Ệ Ớ Ờ Ở Ỡ Ợ Ứ Ừ Ử Ữ Ự Đ đ"` không bị ô vuông; bật `Pseudo-Locale` toàn bộ UI không tràn cắt chữ.
