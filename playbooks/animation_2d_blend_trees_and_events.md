---
doc_id: pb_animation_2d_blend_trees_and_events
title: "2D Blend Trees, Code-Timed Locks & 2D Animation vs Spine (Unity 6000.3)"
domain: rendering_vfx_audio
subtopics: [animator2d, blend_tree, animation_event, spriteskin, spine, procedural_squash]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_03_animation_and_visual_juice, cur_gbr_21_art_audio_animation_deep]
sources:
  - "Unity 6000.3 Manual: Animator Blend Tree 2D, AnimationEvent, com.unity.2d.animation"
starting_numbers:
  move_threshold_sqrmag: 0.01
  crossfade_duration_sec: 0.0
---

## Bài toán & Bối cảnh
Animation nhân vật 2D Top-Down hay bị 3 lỗi: đứng yên xong mặt tự quay về hướng xuống (`Down`), kẹt cứng trạng thái tấn công suốt đời khi bị đánh ngắt giữa chừng trước khi Animation Event kịp bắn, hoặc lúng túng giữa frame-by-frame sprite sheet vs xương (`2D Animation` / `Spine`).

## Mẫu thiết kế chuẩn (Pattern: LastMove Blend Tree + Code-Timed State + StringToHash)
- **Blend Tree 4/8 hướng với `LastMoveX / LastMoveY`:** Dùng `Blend Type = 2D Simple Directional` (hoặc `Freeform Directional`). Chỉ cập nhật `lastMoveDir` khi `moveInput.sqrMagnitude > 0.01f` để truyền cho Idle Blend Tree — nhân vật dừng lại vẫn giữ đúng hướng nhìn cuối cùng.
- **Khóa thời gian bằng code (`lockedUntilTime`) thay vì tin cậy vào Animation Event cuối clip:** Dùng `AnimationEvent` cho âm thanh bước chân hoặc frame bật VFX/hitbox; **nhưng** việc mở khóa trạng thái (`EndAttack`, `EndDash`) phải do timer trong Plain C# state machine kiểm soát (`if (Time.time >= _stateLockedUntil)`), và luôn ép reset trong `OnHurt`/`OnDisable`.
- **Chuyển state trực tiếp bằng `Animator.Play(stateHash)` + `StringToHash`:** Với game 2D phản ứng nhanh, đặt Transition `Has Exit Time = false`, `Transition Duration = 0`, `Can Transition To Self = false`, hoặc gọi thẳng `animator.Play(hash)` kết hợp `Animator.StringToHash` để loại bỏ hoàn toàn độ trễ pha chuyển clip và GC alloc.
- **Chọn công cụ hoạt hình:**
  - *Pixel art sắc nét:* Frame-by-frame Aseprite + **Aseprite Importer** (`com.unity.2d.aseprite`).
  - *Vector/HD-2D cần nhiều trang phục/xương:* `com.unity.2d.animation` (`PSD Importer` + `SpriteSkin` + 2D IK) hoặc **Spine** (cần lưu ý chi phí license theo từng seat nếu team thương mại).

```csharp
// Unity 6000.3 Zero-GC 2D Animator Hash Adapter
using UnityEngine;

public sealed class TopDownAnimatorAdapter
{
    private static readonly int MoveXHash = Animator.StringToHash("MoveX");
    private static readonly int MoveYHash = Animator.StringToHash("MoveY");
    private static readonly int IsMovingHash = Animator.StringToHash("IsMoving");
    private Vector2 _lastFacing = Vector2.down;

    public void UpdateLocomotion(Animator anim, Vector2 moveInput)
    {
        bool moving = moveInput.sqrMagnitude > 0.01f;
        if (moving) _lastFacing = moveInput.normalized;
        anim.SetBool(IsMovingHash, moving);
        anim.SetFloat(MoveXHash, _lastFacing.x);
        anim.SetFloat(MoveYHash, _lastFacing.y);
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Thả phím di chuyển là nhân vật tự quay mặt nhìn xuống dưới (`0, -1`) | Truyền thẳng `moveInput` `(0, 0)` vào tham số Idle Blend Tree | Lưu `_lastFacing` chỉ cập nhật khi `moveInput.sqrMagnitude > 0.01f` |
| Nhân vật đứng bất động vĩnh viễn sau khi bị đánh giữa lúc đang chém | Chờ `AnimationEvent` kết thúc đòn chém để bật lại quyền di chuyển, nhưng clip đã bị ngắt sang Hurt | Quản lý khóa bằng timer `lockedUntilTime` trong code và reset cờ ở `EnterHurt()` |
| Đòn đánh bị trễ 0.25s rồi mới tung ra | Để mặc định `Has Exit Time = true` và `Transition Duration = 0.25s` trên Animator transitions | Tắt `Has Exit Time = false`, đặt `Duration = 0`, `Can Transition To Self = false` |

## Thông số khởi điểm & Kiểm chứng
- Ngưỡng nhận di chuyển: `sqrMagnitude > 0.01f`.
- **Tiêu chí test:** Đi sang Trái rồi thả tay — Idle hướng Trái; đang chém giữa clip bị quái đánh trúng rồi hồi lại — nhân vật vẫn di chuyển và chém tiếp bình thường.
