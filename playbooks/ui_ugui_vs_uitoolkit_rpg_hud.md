---
doc_id: pb_ui_ugui_vs_uitoolkit_rpg_hud
title: "UI Architecture: Canvas Splitting, UI Toolkit vs uGUI & Gamepad Focus (Unity 6000.3)"
domain: ui_ux_localization
subtopics: [ugui, ui_toolkit, canvas_scaler, hud, minimap, tooltip, gamepad_focus, safe_area]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_12_ui_toolkit_ugui_hud_menus_and_gamepad_navigation, cur_gbr_17_rpg_ui_patterns]
sources:
  - "Unity 6000.3 Manual: uGUI CanvasScaler/Selectable/EventSystem, UI Toolkit; GameBuildRAG Synthesis 17"
starting_numbers:
  reference_resolution_w: 1920
  reference_resolution_h: 1080
  canvas_match_width_height: 0.5
  min_readable_font_px_1080p: 20
---

## Bài toán & Bối cảnh
UI RPG chứa rất nhiều thành phần cập nhật liên tục (thanh máu, số sát thương, minimap) lẫn bảng tĩnh (Inventory, Quest Journal, Settings). Nếu gộp hết vào 1 Canvas sẽ gây tụt FPS mỗi lần thanh máu nhúc nhích; dùng `Constant Pixel Size` làm UI bé xíu trên màn 4K; còn đóng cửa sổ Inventory xong thì tay cầm mất tiêu vùng chọn (`focus`).

## Mẫu thiết kế chuẩn (Pattern: Multi-Canvas Split + Modal Focus Stack + Event-Driven HUD)
- **Tách 4 Canvas theo tần suất cập nhật (nếu dùng uGUI):**
  1. `Canvas_HUD_Static` (khung viền tĩnh, tắt `Raycast Target` trên mọi ảnh/chữ không bấm).
  2. `Canvas_HUD_Dynamic` (HP/Stamina/Hotbar cập nhật qua Event Channel).
  3. `Canvas_WorldSpace` (thanh máu quái, popup số sát thương từ pool).
  4. `Canvas_Menus` (Pause, Inventory, Shop, Dialogue — quản lý bởi `UIManager` modal stack).
- **Chọn uGUI vs UI Toolkit:** Giữ **uGUI** cho HUD/WorldSpace/Minimap hoặc dự án cần hiệu ứng/animation Unity Animator trực tiếp; dùng **UI Toolkit** (`.uxml` + `.uss` + Data Binding) cho menu phức tạp, danh sách dài (`ListView` ảo hóa), hoặc Editor Tools. Tránh trộn lẫn 2 hệ thống trên cùng 1 màn hình trừ khi tách hẳn `WorldSpace uGUI` + `Menu UI Toolkit`.
- **Quản lý Ngăn xếp Modal & Khôi phục Focus Gamepad (`UIManager`):** Khi mở panel mới, push `(panel, EventSystem.currentSelectedGameObject)` lên stack và gọi `SetSelectedGameObject(panel.FirstSelected)`. Khi đóng (`PopTopPanel()`), khôi phục đúng nút đã chọn trước đó để người chơi tay cầm không bao giờ bị mất focus.
- **Scale đa độ phân giải & Safe Area:** Đặt `CanvasScaler` = `Scale With Screen Size` (`1920x1080`, `Match = 0.5`), và co vùng biên HUD ngoài theo `Screen.safeArea` nếu hỗ trợ handheld/tai thỏ.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Cập nhật thanh máu hoặc timer làm `Canvas.BuildBatch` chiếm hàng ms mỗi frame | Nhồi cả HUD tĩnh, thanh máu nhảy số liên tục và cửa sổ menu vào chung 1 `Canvas` | Tách `Canvas_HUD_Static`, `Canvas_HUD_Dynamic`, `Canvas_WorldSpace`, `Canvas_Menus`; tắt `Raycast Target` trên label/icon tĩnh |
| Chơi bằng tay cầm/bàn phím đóng Inventory xong không di chuyển vệt chọn được nữa | Đóng panel mà không lưu/khôi phục `EventSystem.currentSelectedGameObject`, hoặc bấm chuột ra khoảng trống làm mất selection | Quản lý qua `UIManager` modal stack + lưu `previousSelection` trước khi mở modal và khôi phục khi đóng |
| UI co rúm ở màn 4K hoặc vỡ mép ở màn hình 16:10 (Steam Deck `1280x800`) | Để `CanvasScaler` ở chế độ `Constant Pixel Size` hoặc neo anchor sai góc | Chuyển sang `Scale With Screen Size` (`Match = 0.5`), đặt Anchor đúng 4 góc/giữa và test trực tiếp ở cả `16:9` lẫn `16:10` |

## Thông số khởi điểm & Kiểm chứng
- Cỡ chữ tối thiểu cho Steam Deck (`1280x800`): tương đương `>= 12px` thực tế (khuyến nghị `>= 20px` tại canvas chuẩn `1080p`).
- **Tiêu chí test:** Mở Inventory → chọn ô bằng tay cầm → bấm Back/Esc đóng lại → focus trả về đúng nút trước đó; thử game ở tỉ lệ `16:9`, `16:10` và `21:9` không che mất HUD.
