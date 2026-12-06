---
doc_id: pb_combat_2d_melee_hitbox_hurtbox
title: "2D Top-Down Melee Combat: Hitbox, Hurtbox & I-Frames (Unity 6000.3)"
domain: combat_feel
subtopics: [combat, hitbox, hurtbox, i_frames, melee, damage_pipeline]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_04_combat_projectiles_and_health, cur_gd_04_combat_system_design_action_feel_and_encounters]
sources:
  - "Unity 6000.3 Scripting API: Physics2D.OverlapBox / ContactFilter2D"
  - "UnityLessonDocs 04 & GameDocs 04"
starting_numbers:
  melee_anticipation_ms: 90
  melee_active_ms: 80
  melee_recovery_ms: 140
  player_post_hit_iframes_sec: 0.65
  enemy_attack_windup_ms: 420
  hurtbox_scale_vs_sprite: 0.75
---

## Bài toán & Bối cảnh
Trong game cận chiến 2D Top-Down, nếu gộp chung collider thân với hitbox tấn công, một nhát chém kéo dài nhiều frame `FixedUpdate` sẽ gây sát thương 5 lần làm chết quái tức thì, hoặc 2 con quái chạm cùng lúc khiến người chơi bốc hơi 100% máu trong 2 frame mà không kịp phản ứng.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Tách 3 Collider khác nhau:**
  1. `FeetCollider` (`CircleCollider2D`, non-trigger): chỉ lo va chạm tường ở chân.
  2. `Hurtbox` (child `Collider2D` với `Is Trigger = true`, layer `PlayerHurtbox`/`EnemyHurtbox`): bao quanh phần thân (`~75%` sprite lõi — hơi nhỏ hơn hình vẽ một chút để người chơi cảm thấy né công bằng).
  3. `Hitbox` (vùng quét `OverlapCircle/OverlapBox` hoặc child trigger bật theo đúng pha `Active` của đòn đánh).
- **Khử trúng lặp trong 1 nhát chém (`HashSet<Collider2D>`):** Tạo `HashSet<Collider2D> _hitThisSwing` xóa sạch khi bắt đầu đòn mới; bỏ qua nếu collider đã nằm trong tập hoặc không implement `IDamageable`.
- **Mercy Invulnerability (`I-Frames`) & Damage Pipeline:** Khi nhận sát thương, bật bộ đếm `iFrameTimer = 0.65s` (bỏ qua mọi hit mới khi `iFrameTimer > 0`, chớp mờ alpha sprite), áp hướng knockback vào Plain C# motor và khóa di chuyển thường trong `stunTimer`.

```csharp
using System.Collections.Generic;
using UnityEngine;

public interface IDamageable
{
    bool TryApplyDamage(in DamagePayload payload);
}

public readonly struct DamagePayload
{
    public readonly int Amount;
    public readonly Vector2 KnockbackDir;
    public readonly float KnockbackForce;

    public DamagePayload(int amount, Vector2 knockbackDir, float knockbackForce)
    {
        Amount = amount;
        KnockbackDir = knockbackDir.normalized;
        KnockbackForce = knockbackForce;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Một nhát chém kiếm giết chết quái ngay vì tính damage 4–6 lần | Collider/Overlap giữ trạng thái active qua nhiều nhịp `FixedUpdate` mà không nhớ mục tiêu đã trúng | Dùng `HashSet<Collider2D> hitThisSwing` ghi lại từng target đã trúng và `Clear()` khi bắt đầu nhát chém mới |
| Bị quái đánh trúng tức thì không kịp né ("đòn láo") | Quái bật hitbox ngay frame đầu hoặc wind-up `< 250ms` | Giữ thời gian wind-up/telegraph của quái `350–550ms` (đòn nặng `650–1000ms`) kèm tín hiệu màu/âm thanh trước khi vào active frames |
| Hai con quái đè lên người chơi rút cạn máu trong 0.05s | Thiếu I-Frames sau khi nhận damage | Cấp `0.5–0.8s` I-Frames sau mỗi lần người chơi trúng đòn |
| Chém trượt hoặc nhân vật đứng im mãi sau khi bị đánh ngắt đòn | Cờ `isAttacking = true` chờ Animation Event cuối đòn vốn đã bị ngắt khi chuyển sang Hurt | Dùng state timeout (`lockedUntilTime`) bằng code và luôn reset cờ `isAttacking` trong `EnterHurt()` / `OnDisable()` |

## Thông số khởi điểm & Kiểm chứng
- Tỉ lệ hitbox đòn đánh người chơi: hơi rộng hơn hình chém `+15–20%`; hurtbox người chơi: `70–80%` thân sprite.
- **Tiêu chí test:** Chém xuyên qua 3 con quái cùng lúc — mỗi con chỉ mất máu **đúng 1 lần**; bị 3 con quái bu đánh liên tục vẫn có khoảng thời gian I-Frames nhấp nháy thoát thân.
