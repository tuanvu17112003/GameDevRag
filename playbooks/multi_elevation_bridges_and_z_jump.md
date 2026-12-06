---
doc_id: pb_multi_elevation_bridges_and_z_jump
title: "2D Multi-Elevation, Bridges (Overpass/Underpass) & Z-Height Jump (Unity 6000.3)"
domain: movement_physics
subtopics: [elevation, bridges, overpass_underpass, z_height, topdown_jump, layer_swap]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_11_day0_project_foundation_layers_collision_matrix_a_9de0d4, ev_ul_yt_nightrun_04_1_multilevel_tilemaps__h-pxkdg1mti]
sources:
  - "Unity 6000.3 Scripting API: Physics2D, ContactFilter2D, SortingGroup, CompositeCollider2D"
  - "CrossCode 2D Elevation Architecture & UnityLessonDocs Day-0 Elevation_1"
starting_numbers:
  max_elevation_tiers: 3
  jump_initial_z_vel: 8.5
  jump_gravity_z: 24.0
  shadow_min_scale_at_peak: 0.55
---

## Bài toán & Bối cảnh
Game Adventure Fantasy 2D Top-Down kiểu *CrossCode* có nhảy qua gờ thấp, đi **cả bên trên cầu lẫn chui dưới gầm cầu** tại cùng một tọa độ `(X, Y)`, và vách đá `2–3` tầng. Nếu di chuyển trực tiếp `Rigidbody2D` theo trục Y để giả lập nhảy thì va chạm tường và Y-sorting bị sai hoàn toàn; còn nếu dùng `Physics2D.IgnoreLayerCollision` toàn cục để đi trên/dưới cầu thì quái hoặc đạn ở tầng khác cũng mất va chạm theo.

## Mẫu thiết kế chuẩn (Pattern: GroundPos + Fake Z-Height + Entity Elevation Layer Swap)
- **Tách mặt đất `(x, y)` và độ cao nhảy ảo `zHeight`:**
  - `Rigidbody2D` chỉ mô phỏng vị trí tiếp đất `(x, y)` bằng `rb.linearVelocity` trong `FixedUpdate()`.
  - Giá trị `zHeight` và `zVelocity` chỉ dịch chuyển `Transform` của `VisualRoot` theo trục Y cục bộ (`visualRoot.localPosition = new Vector3(0f, zHeight, 0f)`).
  - **Shadow Anchor neo đất:** `ShadowRenderer` đứng yên tại `zHeight = 0` trên `GroundDecal` và thu nhỏ tỉ lệ nhẹ theo `zHeight` (`Mathf.Lerp(1f, 0.55f, zHeight / maxJumpHeight)`), giúp người chơi luôn đọc chính xác điểm rơi.
- **Đi trên cầu & dưới gầm cầu (`Overpass / Underpass`):**
  - Chia rõ Tilemap theo tầng: `Walls_Elev0` (Layer tường tầng 0), `Walls_Elev1` (`Layer 18: Elevation_1`), và `Bridge_Overpass`.
  - Dùng `ElevationZoneTrigger` (Collider2D `isTrigger = true`) ở 2 đầu cầu thang/dốc để đổi **cục bộ từng thực thể**:
    1. Đổi `gameObject.layer` (hoặc `footCollider.gameObject.layer`) giữa `Player_Elev0` và `Player_Elev1` (đã cấu hình trong Layer Collision Matrix — không sửa ma trận va chạm toàn cục lúc runtime!).
    2. Đổi `SortingGroup.sortingLayerName` giữa `YSortedEntities` (dưới gầm cầu) và `OverheadEntities` / `Elevation_1` (trên mặt cầu).
- **Lọc va chạm đạn & vách đá theo tầng (`ContactFilter2D`):** Gắn `ElevationLevel` lên đạn/hitbox; khi kiểm tra va chạm hoặc `Physics2D.Raycast`, truyền `ContactFilter2D` khớp đúng mask tầng hiện tại của người bắn để đạn ở tầng cao bay vượt qua vách tầng thấp.

```csharp
// Unity 6000.3 2D Top-Down Fake Z-Height Jump + Ground Shadow + Per-Entity Elevation Swap
using UnityEngine;
using UnityEngine.Rendering;

public sealed class TopDownElevationMotor : MonoBehaviour
{
    [SerializeField] private Transform visualRoot;
    [SerializeField] private Transform groundShadow;
    [SerializeField] private SortingGroup sortingGroup;
    [SerializeField] private float jumpImpulseZ = 8.5f;
    [SerializeField] private float gravityZ = 24.0f;

    public int CurrentElevation { get; private set; }
    public float ZHeight { get; private set; }
    private float _zVel;

    public void TriggerJump()
    {
        if (ZHeight <= 0.001f) _zVel = jumpImpulseZ;
    }

    public void StepVerticalZ(float dt)
    {
        if (ZHeight <= 0f && _zVel <= 0f) return;
        _zVel -= gravityZ * dt;
        ZHeight = Mathf.Max(0f, ZHeight + _zVel * dt);
        if (ZHeight <= 0f) _zVel = 0f;

        visualRoot.localPosition = new Vector3(0f, ZHeight, 0f);
        float s = Mathf.Lerp(1f, 0.55f, Mathf.Clamp01(ZHeight / 1.5f));
        groundShadow.localScale = new Vector3(s, s, 1f);
    }

    public void SetElevationTier(int elevation, int targetPhysicsLayer, string targetSortingLayer)
    {
        CurrentElevation = elevation;
        gameObject.layer = targetPhysicsLayer;
        sortingGroup.sortingLayerName = targetSortingLayer;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Nhân vật nhảy lên thì đi xuyên tường phía trên hoặc bị kẹt vào vách sau | Dịch thẳng `Rigidbody2D.position.y` lên khi nhảy làm hỏng vị trí collider chân đất | Giữ nguyên collider trên mặt đất `(x, y)` và chỉ nâng `VisualRoot` theo biến `zHeight` ảo |
| Dùng `Physics2D.IgnoreLayerCollision` khi qua cầu làm mọi quái ở tầng khác mất va chạm theo | `Physics2D.IgnoreLayerCollision` thay đổi ma trận va chạm toàn cục cho cả scene | Giữ nguyên ma trận Layer; chỉ đổi `gameObject.layer` + `SortingGroup.sortingLayerName` của từng thực thể khi đi qua Trigger chuyển tầng |
| Quái dưới gầm cầu vẫn chém/bắn xuyên sàn trúng người chơi đứng trên cầu | Hitbox và đạn không kiểm tra cùng tầng độ cao `CurrentElevation` | Lưu `elevation` trên `IDamageable` / `Projectile` và bỏ qua va chạm khi lệch tầng (trừ khi chiêu AOE đánh lan nhiều tầng) |
| Bản đồ nhiều tầng nhìn bị phẳng, không phân biệt được tầng nào cao hơn | Mặt sàn trên, mặt đứng vách đá và bóng chân vách có cùng độ sáng/saturation | Áp **Elevation Value Hierarchy**: sàn trên sáng nhất + mép highlight `1px`, mặt đứng vách tối/lạnh hơn `15–25%`, có dải bóng gắt dưới chân vách |

## Thông số khởi điểm & Kiểm chứng
- Giới hạn tối đa **`2–3` tầng cao độ** (`Elevation_0`, `Elevation_1`, `Bridge_Overpass`) trong 1 room để tránh rối Trigger & Collider.
- Tham chiếu minh họa độ tương phản cao độ tại `assets/references/ref_elevation_value_and_cliff_shadows.png`.
- **Tiêu chí test:** (1) Nhân vật nhảy tại chỗ: bóng tròn đứng yên trên sàn và co nhẹ theo đỉnh nhảy, collider chân không trượt lên tường; (2) Đi dưới gầm cầu bị mái cầu che chuẩn xác, đi lên cầu thang ra mặt cầu thì đứng đè lên thành cầu và không đánh nhầm quái dưới gầm.
