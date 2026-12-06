---
doc_id: pb_input_system_rebinding_and_glyphs
title: "New Input System, Runtime Rebinding & Device Glyphs (Unity 6000.3)"
domain: movement_physics
subtopics: [input_system, player_input, rebinding, glyphs, action_maps]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_19_production_ops, cur_gbr_20_platform_accessibility]
sources:
  - "Unity Package com.unity.inputsystem Manual: InputAction, ActionBindings, PlayerInput"
  - "UnityLessonDocs: 13_audio_mixer_scene_transitions_and_input_rebinding.md"
starting_numbers:
  action_map_gameplay: "Gameplay"
  action_map_ui: "UI"
  hold_threshold_sec: 0.4
---

## Bài toán & Bối cảnh
Game 2D Top-Down trên PC/Steam Deck phải hỗ trợ mượt cả Bàn phím/Chuột lẫn Gamepad, chuyển đổi liền mạch giữa Action Map `Gameplay` và `UI` khi mở túi đồ/tạm dừng, cho phép người chơi đổi phím (rebind) lưu lại giữa các lần chơi, và hiển thị đúng icon nút bấm (glyph) theo thiết bị đang dùng.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Tách `InputReaderSO` làm cầu nối duy nhất:** Tạo một `ScriptableObject` wrapper bọc `InputSystem_Actions` (sinh từ `.inputactions`), phát event C# (`OnMove`, `OnAttackPressed`, `OnDashPressed`, `OnPausePressed`) để `PlayerMotor`, `Combat`, `UIManager` đăng ký mà không gắn `PlayerInput` rải rác khắp nơi.
- **Chuyển Action Map tập trung:** Khi mở Pause/Inventory/Dialogue, `InputReaderSO.EnableUIMode()` tắt `Gameplay` map và bật `UI` map (tránh nhân vật vẫn chém khi đang chọn nút trên menu).
- **Rebinding chuẩn Unity Input System:** Disable action trước khi gọi `PerformInteractiveRebinding(bindingIndex)`, lọc bỏ mouse movement hoặc key hủy (`<Keyboard>/escape`), lưu chuỗi `asset.SaveBindingOverridesAsJson()` vào file save hoặc `PlayerPrefs`, và load lại bằng `LoadBindingOverridesFromJson()` ngay lúc boot.
- **Đổi Glyph theo thiết bị:** Lắng nghe `PlayerInput.onControlsChanged` (hoặc `InputUser.onChange`) để đổi sprite icon `[E]` ↔ `[A/Cross]` trên HUD & hướng dẫn.

```csharp
// Rebinding helper pattern (Input System 1.14+ / Unity 6000.3)
using System;
using UnityEngine.InputSystem;

public static class InputRebindUtility
{
    public static InputActionRebindingExtensions.RebindingOperation StartRebind(
        InputAction action, int bindingIndex, Action onComplete, Action onCancel)
    {
        action.Disable();
        return action.PerformInteractiveRebinding(bindingIndex)
            .WithControlsExcluding("Mouse")
            .WithCancelingThrough("<Keyboard>/escape")
            .OnMatchWaitForAnother(0.1f)
            .OnComplete(op => { op.Dispose(); action.Enable(); onComplete?.Invoke(); })
            .OnCancel(op => { op.Dispose(); action.Enable(); onCancel?.Invoke(); })
            .Start();
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Toàn bộ nút UI không bấm được sau khi bật New Input System | `EventSystem` trong scene vẫn dùng `StandaloneInputModule` cũ | Bấm nút thay thế trong Inspector sang `InputSystemUIInputModule` |
| Nhân vật vẫn đánh hoặc di chuyển khi đang mở cửa sổ Inventory | Quên vô hiệu hóa `Gameplay` Action Map khi chuyển sang `UI` | Chuyển đổi dứt khoát giữa `Gameplay` map và `UI` map tại `InputReaderSO` |
| Gọi `PerformInteractiveRebinding` ném `InvalidOperationException` | Action đang ở trạng thái enabled khi bắt đầu rebind | Luôn gọi `action.Disable()` trước khi `.Start()` và `action.Enable()` trong `OnComplete`/`OnCancel` |
| Đổi sang tay cầm nhưng nút vẫn hiện `[Space]` trên HUD | Hardcode chữ phím bấm trong text hướng dẫn thay vì token/glyph | Dùng lookup bảng glyph theo `currentControlScheme` (`Keyboard&Mouse` vs `Gamepad`) |

## Thông số khởi điểm & Kiểm chứng
- Bật `Input System Package (New)` độc quyền trong `Player Settings -> Active Input Handling` (tránh để `Both` nếu không có plugin cũ bắt buộc).
- **Tiêu chí test:** Đổi phím Dash từ `Space` sang `Shift`, tắt mở lại game kiểm tra vẫn giữ `Shift`; rút/cắm hoặc chạm gamepad kiểm tra icon HUD đổi sang glyph tay cầm trong < 1s.
