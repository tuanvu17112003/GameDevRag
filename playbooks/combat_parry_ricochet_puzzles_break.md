---
doc_id: pb_combat_parry_ricochet_puzzles_break
title: "Action-RPG Combat: Aimed Ricochet Puzzles, Perfect Parry & Stagger Break (Unity 6000.3)"
domain: combat_feel
subtopics: [ricochet_projectile, puzzle_switch, perfect_parry, stagger_break, action_adventure]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_04_combat_projectiles_and_health, cur_gd_04_game_feel_combat_hitstop_and_camera]
sources:
  - "Unity 6000.3 Scripting API: Physics2D.Raycast, ContactFilter2D, Vector2.Reflect"
  - "CrossCode / Alabaster Dawn Action-Adventure Combat & Ricochet Puzzle Design"
starting_numbers:
  parry_window_ms: 135
  parry_cooldown_ms: 350
  ricochet_max_bounces: 3
  break_vulnerable_sec: 2.5
  break_damage_multiplier: 1.75
---

## Bài toán & Bối cảnh
Game Action-Adventure kiểu *CrossCode* / *Alabaster Dawn* cần 2 cơ chế liên kết chặt giữa chiến đấu và giải đố: (1) **đạn nảy tường có kiểm soát (`Ricochet`)** để vừa đánh vòng qua lưng quái cầm khiên vừa kích hoạt công tắc giải đố sau góc khuất, và (2) **đỡ đòn / phản đòn (`Guard & Perfect Parry`)** tích thanh choáng **Stagger/Break** để thưởng cho kỹ năng người chơi mà không làm combat bị ì.

## Mẫu thiết kế chuẩn (Pattern: Pre-Allocated ContactFilter2D Raycast + Timed Parry Window + Break State)
- **Đạn bật tường sạch GC bằng `Physics2D.Raycast` + `ContactFilter2D`:**
  - Mỗi bước di chuyển `step = speed * dt`, dùng `Physics2D.Raycast(pos, dir, wallAndTargetFilter, _hitBuffer, step)` (với `_hitBuffer` là `List<RaycastHit2D>` cấp phát sẵn 1 lần, không dùng `Physics2D.RaycastAll` hay `*NonAlloc`).
  - Khi chạm tường có tag/layer `RicochetWall`: tính hướng nảy `dir = Vector2.Reflect(dir, hit.normal)`, đẩy lùi điểm bắt đầu `pos = hit.point + hit.normal * 0.02f` để tránh kẹt ngay bên trong tường frame kế tiếp, giảm `remainingBounces--`, và phát SFX + tia lửa đúng mặt phẳng pháp tuyến.
  - Đạn mang sẵn `ElementTag` + `bounceCount` để kích hoạt `IRicochetTarget` (công tắc giải đố yêu cầu tối thiểu `bounceCount >= 1`, hoặc phá khiên từ phía sau lưng enemy).
- **Guard vs Perfect Parry & Stagger Break:**
  - Tách input nhấn giữ đỡ (`Guard`) và khoảnh khắc bắt đầu nhấn (`parryTimer = 0.135f` chỉ mở khi `WasPressedThisFrame()`).
  - Nếu trúng đòn khi `parryTimer > 0`: triệt tiêu 100% sát thương, hoàn stamina/SP, kích hitstop ngắn (`~70ms`), và cộng lượng lớn điểm choáng (`+35–50%`) vào `StaggerMeter` của kẻ địch.
  - Khi `StaggerMeter >= Max`: đối thủ chuyển sang trạng thái **Break** trong `2.5s`, tạm ngắt siêu giáp, hiện shader nhấp nháy + nhận `1.75x` sát thương.

```csharp
// Unity 6000.3 Zero-GC Ricochet Raycast Step + Vector2.Reflect
using System.Collections.Generic;
using UnityEngine;

public static class RicochetStepUtility
{
    public static bool TryAdvanceOrBounce(
        ref Vector2 pos,
        ref Vector2 dir,
        ref int bouncesLeft,
        float stepDist,
        ContactFilter2D wallFilter,
        List<RaycastHit2D> hitBuffer)
    {
        hitBuffer.Clear();
        int count = Physics2D.Raycast(pos, dir, wallFilter, hitBuffer, stepDist);
        if (count == 0)
        {
            pos += dir * stepDist;
            return true;
        }

        RaycastHit2D hit = hitBuffer[0];
        if (bouncesLeft <= 0)
        {
            pos = hit.point;
            return false;
        }

        bouncesLeft--;
        dir = Vector2.Reflect(dir, hit.normal).normalized;
        pos = hit.point + hit.normal * 0.02f;
        return true;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Đạn nảy tường (`ricochet`) bị kẹt rung tại chỗ hoặc bật sai hướng ngay ở góc tường | Không lùi `pos` ra khỏi mặt phẳng va chạm (`hit.normal * epsilon`) hoặc bật `queriesStartInColliders = true` | Tắt `Physics2D.queriesStartInColliders = false` và cộng offset `hit.normal * 0.02f` sau mỗi lần `Vector2.Reflect` |
| Dùng `Physics2D.RaycastAll` hoặc `RaycastNonAlloc` cho đường đạn nảy nhiều phát | Gây rác GC trên mỗi frame bay hoặc dùng API `*NonAlloc` cũ | Dùng overload `Physics2D.Raycast(origin, dir, ContactFilter2D, List<RaycastHit2D>, dist)` chuẩn Unity 6 |
| Người chơi spam giữ nút Đỡ vẫn kích hoạt được Perfect Parry liên tục | Mở `parryTimer` dựa trên trạng thái giữ nút thay vì cạnh lên + thiếu thời gian hồi | Chỉ kích `parryTimer` trên `WasPressedThisFrame()`, đặt `parryCooldown = 0.35s` nếu thả ra quá sớm |
| Người chơi dùng đường đạn thường bắn thẳng vẫn mở được khóa cửa puzzle bật tường | Công tắc giải đố chỉ kiểm tra va chạm đạn mà không kiểm tra số lần nảy | Gắn `minBouncesRequired` trên `IRicochetSwitch` và truyền `bounceCount` theo từng viên đạn |

## Thông số khởi điểm & Kiểm chứng
- Cửa sổ **Perfect Parry:** `120–150ms` ở `60fps` (`~7–9` frames); giữ nút ngoài cửa sổ vẫn đỡ giảm `60–75%` sát thương chip damage để người mới không nản.
- **Tiêu chí test:** (1) Bắn đạn chéo `45°` vào tường gạch nảy đủ `3` lần không kẹt và kích hoạt đúng switch sau góc khuất; (2) Dùng Profiler xác nhận `0 B` GC Alloc khi đạn bay và nảy tường.
