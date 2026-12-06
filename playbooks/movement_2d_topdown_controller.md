---
doc_id: pb_movement_2d_topdown_controller
title: "2D Top-Down Movement, Input Buffering & Dash (Unity 6000.3)"
domain: movement_physics
subtopics: [movement2d, input_system, physics2d, dash, knockback]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [ev_ul_movement_2d, ev_gd_celeste_feel]
sources:
  - "Unity 6000.3 Manual: Rigidbody2D & Input System"
  - "UnityLessonDocs: 01_movement_input_and_physics2d.md & 11_day0_project_foundation"
  - "Maddy Thorson / EXOK: Celeste Game Feel & Input Buffering"
starting_numbers:
  move_speed_units_per_sec: 5.5
  dash_speed_units_per_sec: 16.0
  dash_duration_sec: 0.16
  dash_cooldown_sec: 0.55
  input_buffer_sec: 0.12
  feet_collider_radius_units: 0.32
---

## Bài toán & Bối cảnh
Điều khiển nhân vật trong game 2D Top-Down (ARPG, Zelda-like, roguelite) đòi hỏi di chuyển mượt cả 8 hướng, không nhanh hơn theo đường chéo, không kẹt góc tường Tilemap, phản hồi nút Dash/Attack nhạy trong lúc đang recovery, và tách biệt rõ va chạm vật lý ở chân với vùng nhận sát thương ở thân.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Tách dữ liệu cấu hình (`MovementConfigSO`):** Lưu `moveSpeed`, `dashSpeed`, `dashDuration`, `inputBufferWindow` trong `ScriptableObject` chỉ đọc, copy sang biến runtime khi `Awake()`.
- **Plain C# State & Input Buffer (`TopDownMotorLogic`):** Đọc hướng di chuyển và lưu timestamp lần bấm Dash/Attack gần nhất (`bufferExpiryTime = now + 0.12f`) trong `Update()` / Input System callback; chỉ tiêu thụ buffer và tính vector vận tốc trong `FixedUpdate()`.
- **Thin `MonoBehaviour` Adapter (`PlayerMotor2D`):**
  - Áp `Vector2.ClampMagnitude(rawInput, 1f)` để giữ tốc độ chéo bằng tốc độ thẳng nhưng vẫn bảo toàn độ nghiêng analog stick.
  - Gán trực tiếp `rb.linearVelocity = targetVel` (Unity 6 — **không** nhân `Time.fixedDeltaTime`).
  - Khóa ghi đè vận tốc di chuyển khi đang Dash hoặc Knockback (`if (stunTimer > 0f || isDashing) return;`).
  - Tách collider chân nhỏ (`CircleCollider2D` trên layer `PlayerFoot` với `PhysicsMaterial2D` friction = 0) khỏi child `Trigger` `Hurtbox` trên thân. Khi Dash qua hố sâu (`Pit_Water`), đổi layer sang `PlayerDash` tạm thời thay vì gọi `IgnoreCollision` hàng loạt.

```csharp
// Plain C# + Unity 6000.3 Rigidbody2D.linearVelocity adapter pattern
public sealed class TopDownMotorLogic
{
    private float _dashBufferUntil;

    public void QueueDash(float now, float bufferWindow) => _dashBufferUntil = now + bufferWindow;

    public bool ConsumeDash(float now)
    {
        if (now > _dashBufferUntil) return false;
        _dashBufferUntil = -1f;
        return true;
    }

    public static Vector2 ComputeMoveVelocity(Vector2 rawInput, float moveSpeed)
        => Vector2.ClampMagnitude(rawInput, 1f) * moveSpeed;
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Di chuyển chéo nhanh hơn 41.4% | Cộng thẳng `(1, 1)` độ dài `sqrt(2)` nhân với `moveSpeed` | Dùng `Vector2.ClampMagnitude(rawInput, 1f)` trước khi nhân tốc độ |
| Nhân vật bị kẹt/khựng trên tường Tilemap phẳng | Dùng `BoxCollider2D` sắc cạnh đụng mép từng tile riêng lẻ | Dùng `CircleCollider2D` / `CapsuleCollider2D` ở chân + `TilemapCollider2D` (`Composite Operation`) + `CompositeCollider2D` + `Static` `Rigidbody2D` |
| Bấm Dash/Attack thỉnh thoảng bị mất nút | Kiểm tra `WasPressedThisFrame()` bên trong `FixedUpdate()` | Đọc input ở `Update()` hoặc Input callback, ghi vào timestamp buffer rồi tiêu thụ ở `FixedUpdate()` |
| Knockback hoặc Dash bị triệt tiêu ở frame kế tiếp | `FixedUpdate()` gán đè `rb.linearVelocity = moveInput * speed` liên tục | Chặn nhánh di chuyển thường bằng `if (stunTimer > 0f || isDashing) return;` |
| Lỗi compile hoặc dùng API cũ khi nâng cấp Unity 6 | Copy `rb.velocity` / `rb.drag` hoặc `Input.GetAxis` từ tutorial 2019–2022 | Dùng `rb.linearVelocity` / `rb.linearDamping`, `CollisionDetectionMode2D.Continuous` cho dash/đạn nhanh, và New Input System |

## Thông số khởi điểm & Kiểm chứng
- `Rigidbody2D`: `Body Type = Dynamic`, `Gravity Scale = 0`, `Freeze Rotation Z = true`, `Interpolation = Interpolate`.
- `Physics2D` Project Settings: `Gravity = (0, 0)`, `queriesStartInColliders = false`, `autoSyncTransforms = false`.
- **Tiêu chí test Play Mode:** (1) Chạy chéo 10s so với chạy ngang cùng khoảng thời gian có quãng đường bằng nhau; (2) Miết sát tường Tilemap 90 độ không bị khựng; (3) Bấm Dash trước khi hết cooldown `<= 100ms` vẫn tự kích hoạt ngay khi hồi.
