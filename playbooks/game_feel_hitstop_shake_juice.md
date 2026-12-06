---
doc_id: pb_game_feel_hitstop_shake_juice
title: "Game Feel: Hitstop, MaterialPropertyBlock Flash & Trauma Shake (Unity 6000.3)"
domain: combat_feel
subtopics: [game_feel, hitstop, screenshake, hit_flash, squash_stretch, cinemachine_impulse]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_01_game_design_and_game_feel, cur_ul_03_animation_and_visual_juice]
sources:
  - "Masahiro Sakurai: Hitstop Techniques; Squire/Nijman: Art of Screenshake; Cinemachine 3 Impulse"
starting_numbers:
  hitstop_light_ms: 35
  hitstop_heavy_ms: 85
  hit_flash_frames: 3
  hit_flash_duration_sec: 0.08
  camera_impulse_duration_sec: 0.14
  squash_scale_x: 1.2
  squash_scale_y: 0.82
---

## Bài toán & Bối cảnh
Cùng một cơ chế đánh kiếm hoặc bắn súng, game thiếu phản hồi (*hitstop*, *hit flash*, rung màn hình ngắn, âm thanh biến thiên pitch, knockback) sẽ có cảm giác hụt hẫng như đánh vào không khí; ngược lại lạm dụng rung màn hình mạnh liên tục lại gây buồn nôn và che khuất đạn.

## Mẫu thiết kế chuẩn (Pattern: Centralized Feel Service + MaterialPropertyBlock + CinemachineImpulse)
- **Hitstop tập trung (`HitstopController`):** Chỉ dùng **1 bộ đếm thời gian** tập trung dùng `WaitForSecondsRealtime(duration)` đặt `Time.timeScale = 0f` (hoặc tạm dừng Animator/Motor riêng nếu không muốn dừng hạt/UI), **chống chồng lấn** (`if (_isFrozen) return;` hoặc ghi đè lấy max duration) và **bắt buộc khôi phục `Time.timeScale = 1f`** trong `OnDisable()` / đổi scene.
- **Hit Flash không tạo Material Instance:** Dùng `MaterialPropertyBlock` bật property `_FlashAmount` (`0..1`) trên `SpriteRenderer` của mục tiêu bị đánh rồi trả về `0` sau `0.08s`.
- **Trauma-Based Screenshake (`CinemachineImpulseSource`):** Kích hoạt impulse ngắn (`80–160ms`), định hướng theo vector đánh, nhân với hệ số bình phương (`trauma * trauma`) và hệ số Accessibility `screenShakeIntensity` (`0..100%`) trong Settings người chơi.
- **Squash & Stretch trên Visual Child:** Co giãn chỉ trên `VisualRoot` (child), **tuyệt đối không** scale GameObject gốc chứa `Rigidbody2D`/`Collider2D`.

```csharp
// Zero-leak hit flash via MaterialPropertyBlock (Unity 6000.3)
using UnityEngine;

public sealed class SpriteFlashHelper
{
    private static readonly int FlashAmountId = Shader.PropertyToID("_FlashAmount");
    private readonly MaterialPropertyBlock _mpb = new();

    public void SetFlash(SpriteRenderer renderer, float amount)
    {
        renderer.GetPropertyBlock(_mpb);
        _mpb.SetFloat(FlashAmountId, Mathf.Clamp01(amount));
        renderer.SetPropertyBlock(_mpb);
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Game bị đứng cứng ở `Time.timeScale = 0` khi chuyển màn hoặc nhân vật chết giữa lúc hitstop | Đổi `Time.timeScale = 0` mà coroutine bị hủy trước khi reset về `1f`, hoặc dùng `WaitForSeconds` thay vì `WaitForSecondsRealtime` | Dùng `WaitForSecondsRealtime`, quản lý qua một `HitstopController` duy nhất và luôn reset `Time.timeScale = 1f` ở `OnDisable()` / Scene transition |
| Rung màn hình quá mạnh làm người chơi chóng mặt hoặc không né được đạn | Amplitude quá lớn kéo dài > 0.3s ở mọi đòn đánh nhẹ | Giữ shake ngắn (`80–160ms`), dùng suy giảm bậc 2, tách nhẹ vs nặng và cung cấp thanh trượt `0–100%` trong Accessibility |
| Đổi màu trắng khi đánh trúng gây rò rỉ bộ nhớ & tăng draw call | Gọi `spriteRenderer.material.SetFloat(...)` tạo bản sao Material riêng cho từng quái | Dùng chung Material và cập nhật qua `MaterialPropertyBlock` |
| Co giãn nhân vật làm collider nảy xuyên tường | Scale trực tiếp root transform chứa `Rigidbody2D` / `Collider2D` | Đặt `SpriteRenderer` ở GameObject con `Visual` và chỉ scale `Visual` |

## Thông số khởi điểm & Kiểm chứng
- Đòn nhẹ: hitstop `30–45ms`, impulse `0.15`; đòn chí mạng/kết liễu: hitstop `70–95ms`, impulse `0.45`.
- **Tiêu chí test:** Chém 10 quái liên tiếp và chuyển scene đúng lúc hitstop — `Time.timeScale` luôn về `1.0f`; `SpriteRenderer` không tạo `Material (Instance)` trong Profiler.
