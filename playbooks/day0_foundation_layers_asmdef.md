---
doc_id: pb_day0_foundation_layers_asmdef
title: "Day-0 Foundation: Physics2D Layers, .asmdef & Scene Boot (Unity 6000.3)"
domain: foundation
subtopics: [project_settings, layer_collision_matrix, asmdef, prefab_variants, boot_scene, enter_play_mode]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_11_day0_project_foundation_layers_collision_matrix_and_prefabs]
sources:
  - "Unity 6000.3 Manual: Physics2D Layer Collision Matrix, Assembly Definitions, Domain Reload"
  - "UnityLessonDocs: 11_day0_project_foundation_layers_collision_matrix_and_prefabs.md"
starting_numbers:
  layer_walls_solid: 6
  layer_pit_water: 7
  layer_player_foot: 8
  layer_player_hurtbox: 9
  layer_player_dash: 10
  layer_companion_foot: 11
  layer_enemy_foot: 12
  layer_enemy_hurtbox: 13
  layer_player_projectile: 14
  layer_enemy_projectile: 15
  layer_interactable_pickup: 16
  layer_camera_bounds: 17
---

## Bài toán & Bối cảnh
Dự án Unity 2D Top-Down nếu không khóa cấu trúc Layer, Assembly Definitions (`.asmdef`), Prefab Variants và Boot scene ngay từ Ngày 0 sẽ nhanh chóng gặp bug dây chuyền: đạn va trúng nước/hố, Companion chặn cửa 2 ô, biên dịch lại mất 15 giây, và mở scene dungeon trực tiếp bị thiếu Player/HUD.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Tách Assembly Definitions (`.asmdef`):**
  - `Game.Core`: Plain C# models, interfaces (`IDamageable`, `IInteractable`), Event Channels SO — **không** tham chiếu `Game.Gameplay` hay `Game.UI`.
  - `Game.Gameplay`: Movement, Combat, AI, Inventory — tham chiếu `Game.Core`.
  - `Game.UI`: HUD/Menu adapters — chỉ lắng nghe event/state từ `Game.Core`, không sửa biến nội bộ Player.
  - `Game.Tests`: EditMode & PlayMode NUnit tests.
- **Tách Physics2D Layers (User Layers `6–17`) & Layer Collision Matrix chuẩn dự án:**
  - `6: Walls_Solid` (CompositeCollider2D — chặn chân + đạn + raycast tầm nhìn), `7: Pit_Water` (CompositeCollider2D — chặn đi bộ, cho đạn & `PlayerDash` đi qua).
  - `8: PlayerFoot` (CircleCollider2D friction `0`), `9: PlayerHurtbox` (Trigger thân), `10: PlayerDash` (chỉ va `Walls_Solid`), `11: CompanionFoot` (bỏ tick va `PlayerFoot` & `EnemyFoot`).
  - `12: EnemyFoot`, `13: EnemyHurtbox` (Trigger), `14: PlayerProjectile` (Hitbox/đạn Player — chỉ va `EnemyHurtbox`, `Walls_Solid`), `15: EnemyProjectile` (Hitbox/đạn Enemy — chỉ va `PlayerHurtbox`, `Walls_Solid`), `16: Interactable_Pickup` (Trigger), `17: CameraBounds` (`CinemachineConfiner2D` — **bỏ tick toàn bộ matrix**).
  - Luôn truy cập qua `LayerMask.NameToLayer(...)` trong `PhysicsLayers` (một số tài liệu Tier 3 cũ ghi đảo slot `9`/`12`, chỉ cần thống nhất 1 bảng slot này).
- **Render / Sorting Layers nền (từ xa → gần):** `Ground` → `GroundDecal` (thảm/bóng chân) → `YSortedEntities` (URP `Renderer2DData` `Transparency Sort Mode = Custom Axis (0, 1, 0)`, Pivot chân `(0.5, 0.0)`, `SortingGroup`) → `OverheadCanopy` → `VFX_Overlay` → `WorldUI` (popup sát thương, thanh máu quái).
- **Additive Boot Scene + Prefab Variants:** Scene `_Boot` giữ `Persistent_Gameplay` (Player, Camera, HUD, Audio) và load các map `Map_*` theo chế độ Additive. Tạo `PF_Enemy_Base` rồi kế thừa mọi quái bằng **Prefab Variants**.

```csharp
// Reset static event channels cleanly when Enter Play Mode skips Domain Reload
using UnityEngine;

public static class RuntimeStaticReset
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        // Reset static registries or plain C# caches here
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Đạn bị chặn bởi mặt nước hoặc hố vực | Gộp tường đặc và hố/nước vào chung một layer `Walls` | Tách `Walls_Solid` (chặn chân + đạn) khỏi `Pit_Water` (chỉ chặn `PlayerFoot`, cho đạn và `PlayerDash` bay qua) |
| Companion kẹt cứng với Player trong hành lang 2 ô | Để `Companion` và `PlayerFoot` va chạm nhau trong Layer Collision Matrix | Đặt Companion ở layer `CompanionFoot` và bỏ chọn va chạm với `PlayerFoot` |
| Bấm Play trực tiếp trong `Map_Dungeon01` lỗi thiếu Player/Camera | Map additive thiếu scene gốc `Persistent_Gameplay` | Thêm `#if UNITY_EDITOR` bootstrapper bằng `[RuntimeInitializeOnLoadMethod]` tự load additive `Persistent_Gameplay` nếu chưa có |
| Bật Enter Play Mode nhanh bị dính listener cũ | Tắt Domain Reload nhưng giữ `static event` hoặc singleton chưa reset | Reset mọi trường/sự kiện `static` trong `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]` |
| Sửa một component quái phải mở sửa tay 25 Prefab | Copy-paste tạo 25 Prefab rời thay vì kế thừa | Dùng `PF_Enemy_Base` làm gốc và sinh mọi quái từ **Prefab Variants** |

## Thông số khởi điểm & Kiểm chứng
- `TextureImporter` Preset mặc định cho 2D Pixel/Top-Down: `Filter Mode = Point`, `Mip Maps = Off`, `Compression = None`, `Pivot = Bottom`.
- `Physics2D`: `Gravity = (0, 0)`, `queriesStartInColliders = false`, `autoSyncTransforms = false`.
- **Tiêu chí test:** Mở bất kỳ scene `Map_*` nào bấm Play đều tự nạp `Persistent_Gameplay` sạch sẽ; đổi 1 trường trên `PF_Enemy_Base` lan xuống toàn bộ Variant; kiểm tra Layer Collision Matrix không còn va chạm thừa.
