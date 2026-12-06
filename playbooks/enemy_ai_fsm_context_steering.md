---
doc_id: pb_enemy_ai_fsm_context_steering
title: "Enemy AI: FSM, Context Steering, NavMeshPlus & Attack Tokens (Unity 6000.3)"
domain: ai_navigation
subtopics: [fsm, context_steering, navmeshplus, grid_astar, line_of_sight, attack_token]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_05_enemy_ai_and_2d_pathfinding, cur_gbr_18_ai_movement_world_cycles, ev_gh_sv_steer_contextsteering, ev_gh_navmeshplus_navmeshsurface]
sources:
  - "SunnyValley Context Steering; h8man/NavMeshPlus; UnityLessonDocs 05"
starting_numbers:
  steering_directions: 8
  aggro_enter_radius: 6.0
  aggro_exit_leash_radius: 9.5
  max_simultaneous_attackers: 3
  ai_sense_tick_sec: 0.15
---

## Bài toán & Bối cảnh
Quái trong game 2D Top-Down nếu chỉ gọi `Vector2.MoveTowards` sẽ kẹt cứng vào góc tường, chồng khít thành 1 cục, và lao vào đánh hội đồng cùng một frame. Mặt khác, built-in `NavMeshAgent` của Unity mặc định xoay theo mặt phẳng 3D `X-Z`, làm sprite 2D quay ngang `90°` biến mất khỏi màn hình.

## Mẫu thiết kế chuẩn (Pattern: Plain C# Steering/FSM + Token Ring + Thin Adapter)
- **Tách bộ não AI sang Plain C# (`EnemyBrainFSM` + `ContextSteeringSolver`):**
  - **Context Steering 8/12 hướng:** Mảng `interest[8]` (hướng về mục tiêu / né tầm xa) trừ đi `danger[8]` (tia phát hiện tường `Walls_Solid` + bạn đồng minh gần) → chọn hướng tổng hợp mượt mà không kẹt góc, không cần NavMesh cho đấu trường thoáng.
  - **Tìm đường có chướng ngại phức tạp:** Dùng **Grid A*** trên mảng 2D Tilemap (nếu map theo ô) hoặc **`h8man/NavMeshPlus`** (xoay `NavMeshSurface` góc `(-90, 0, 0)`, gắn `CollectSources2d`, tắt `agent.updateRotation = false; agent.updateUpAxis = false;`).
- **Hysteresis Aggro & Attack Token Ring:**
  - Dùng 2 bán kính tách nhau (`enter = 6.0U`, `leash = 9.5U`) kèm `Line-of-Sight` raycast để quái không nhấp nháy đuổi/dừng ở mép tầm nhìn.
  - Quản lý số quái được phép lao vào chém cùng lúc qua `AttackTokenCoordinator` (`max 2–3` token); các con còn lại đi vòng quanh ở cự ly chờ.
- **Giảm tải CPU:** Quét raycast/A* theo nhịp `0.1–0.2s` (stagger offset theo từng con quái) thay vì chạy mọi frame.

```csharp
// Plain C# 8-direction Context Steering core solver
using UnityEngine;

public static class ContextSteering2D
{
    public static readonly Vector2[] Directions =
    {
        new(0, 1), new Vector2(1, 1).normalized, new(1, 0), new Vector2(1, -1).normalized,
        new(0, -1), new Vector2(-1, -1).normalized, new(-1, 0), new Vector2(-1, 1).normalized
    };

    public static Vector2 ChooseDirection(float[] interest, float[] danger)
    {
        Vector2 sum = Vector2.zero;
        for (int i = 0; i < Directions.Length; i++)
        {
            float weight = Mathf.Clamp01(interest[i] - danger[i]);
            sum += Directions[i] * weight;
        }
        return sum.sqrMagnitude > 0.001f ? sum.normalized : Vector2.zero;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Gắn `NavMeshAgent` vào nhân vật 2D làm sprite biến mất | `NavMeshAgent` ép xoay transform lên mặt phẳng 3D X-Z | Dùng `NavMeshPlus` (`NavMeshSurface` xoay `(-90, 0, 0)`), đặt `agent.updateRotation = false; agent.updateUpAxis = false;` |
| 10 con quái dồn chồng lên đúng 1 tọa độ nhìn như 1 con | Không có lực đẩy tách bầy (`Separation`) | Cộng vector đẩy ngược khỏi đồng minh trong bán kính `0.8–1.2U` hoặc tính vào mảng `danger[]` của Context Steering |
| Quái đứng giật qua lại ở ranh giới tầm đuổi | Chỉ dùng 1 bán kính `aggroRadius` duy nhất cho cả phát hiện và bỏ đuổi | Tách `enterRadius` (`6.0U`) và `exitLeashRadius` (`9.5U`) có trễ (hysteresis) |
| Gọi `BuildNavMesh()` lúc vào phòng sinh map xong vẫn không có đường đi | Sinh Tilemap/Collider xong nhưng gọi bake ngay trước khi Physics2D cập nhật | Chờ `yield return new WaitForFixedUpdate();` (hoặc gọi `Physics2D.SyncTransforms()`) trước khi bake NavMeshPlus |

## Thông số khởi điểm & Kiểm chứng
- Bán kính separation giữa quái: `0.9U`; AI sense tick `0.15s`.
- **Tiêu chí test:** Thả 8 con quái vào phòng có cột chữ L — quái tự vòng qua cột tiếp cận người chơi mà không chồng khít lên nhau và tối đa 3 con tấn công đồng thời.
