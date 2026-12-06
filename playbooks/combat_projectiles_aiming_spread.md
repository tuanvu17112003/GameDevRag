---
doc_id: pb_combat_projectiles_aiming_spread
title: "2D Top-Down Projectiles, Mouse Aiming & LayerMask (Unity 6000.3)"
domain: combat_feel
subtopics: [projectiles, aiming, layermask, continuous_collision, object_pool]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_04_combat_projectiles_and_health]
sources:
  - "Unity 6000.3 Scripting API: Physics2D, Rigidbody2D.linearVelocity, Camera.ScreenToWorldPoint"
  - "UnityLessonDocs: 04_combat_projectiles_and_health.md"
starting_numbers:
  bullet_speed_units_per_sec: 18.0
  bullet_lifetime_sec: 2.5
  spread_deg_shotgun: 18.0
---

## Bài toán & Bối cảnh
Bắn đạn trong game 2D Top-Down hay gặp 4 lỗi kinh điển: hướng đạn bị lệch vì tọa độ Z camera, súng lật ngược khi xoay sang trái, đạn xuyên tường mỏng ở tốc độ cao, hoặc đạn tự nổ ngay trên vùng trigger aura/aggro của quái.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + Pooled Projectile + Bitmask Check)
- **Tính điểm ngắm chuột chuẩn trên mặt phẳng `Z = 0`:** Dùng `Pointer.current.position.ReadValue()` (New Input System), truyền `screenPos.z = -cam.transform.position.z` vào `cam.ScreenToWorldPoint(...)`, rồi ép `worldPos.z = 0f` trước khi chuẩn hóa hướng `(worldPos - firePoint.position).normalized`.
- **Xoay vũ khí & Lật trục Y:** Tính `angle = Mathf.Atan2(dir.y, dir.x) * Mathf.Rad2Deg`. Nếu `Mathf.Abs(angle) > 90f` thì đặt `weaponSprite.flipY = true` để súng/cung không bị chổng ngược.
- **Vật lý viên đạn:** Dùng `Rigidbody2D` với `Gravity Scale = 0`, `Collision Detection = Continuous` (chống xuyên tường ở tốc độ cao), gán `rb.linearVelocity = dir * speed`, quản lý sinh/hủy bằng `ObjectPool<Projectile>`.
- **Kiểm tra `LayerMask` chuẩn bitmask:** Kiểm tra `(hitMask.value & (1 << other.gameObject.layer)) != 0` và bỏ qua các `Collider2D` là `isTrigger` không phải Hurtbox (hoặc tách Layer `EnemyAggro` không chạm Layer `PlayerProjectile`).

```csharp
// Unity 6000.3 mouse aiming + bitmask helper
using UnityEngine;
using UnityEngine.InputSystem;

public static class TopDownAimUtility
{
    public static Vector2 GetAimDirection2D(Camera cam, Vector2 origin)
    {
        Vector2 screen = Pointer.current != null ? Pointer.current.position.ReadValue() : Vector2.zero;
        Vector3 world = cam.ScreenToWorldPoint(new Vector3(screen.x, screen.y, -cam.transform.position.z));
        Vector2 delta = new Vector2(world.x, world.y) - origin;
        return delta.sqrMagnitude > 0.0001f ? delta.normalized : Vector2.right;
    }

    public static bool MatchesMask(int layer, LayerMask mask) => (mask.value & (1 << layer)) != 0;
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Tia đạn bay lệch tâm hoặc đứng yên khi nhân vật dịch chuyển | Gọi `ScreenToWorldPoint` với `z = 0` trả về `Z = -10` (mặt phẳng camera) làm sai vector | Truyền `-cam.transform.position.z` vào Z trước khi chuyển đổi và ép kết quả `z = 0f` |
| Đạn nổ ngay trên người bắn hoặc nổ giữa không khí trống | `Physics2D.queriesStartInColliders = true` hoặc đạn kích nổ trên trigger `AggroZone` của quái | Tắt `queriesStartInColliders = false`, cấu hình Layer Collision Matrix chỉ cho đạn chạm `Walls_Solid` và `EnemyHurtbox` |
| Kiểm tra layer trúng đạn luôn trả về `false` | Viết nhầm `if (other.gameObject.layer == hitMask)` thay vì dịch bit | Dùng `(hitMask.value & (1 << other.gameObject.layer)) != 0` |
| Đạn bay quá nhanh xuyên qua tường dày 1 tile | Để `Collision Detection = Discrete` trên `Rigidbody2D` viên đạn | Chuyển `Collision Detection = Continuous` cho đạn nhanh (> 12 units/s) và nhân vật khi dash |

## Thông số khởi điểm & Kiểm chứng
- Luôn giữ `lifetimeTimer` để trả đạn bay ra ngoài màn hình về `ObjectPool` (không để đạn bay vô tận).
- **Tiêu chí test:** Xoay chuột 360 độ quanh nhân vật kiểm tra súng không lộn ngược và đạn bay đúng hướng con trỏ; bắn đạn tốc độ `25 units/s` vào tường 1 tile không bị xuyên thủng.
