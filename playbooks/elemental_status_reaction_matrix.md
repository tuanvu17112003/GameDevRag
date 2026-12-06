---
doc_id: pb_elemental_status_reaction_matrix
title: "Elemental & Status Effect Architecture: Stack Rules & Reaction Matrix (Unity 6000.3)"
domain: rpg_systems
subtopics: [elemental_system, status_effects, reaction_matrix, aura, tick_stack_refresh]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_09_elemental_status_system, p0_elem_doucet_stacking]
sources:
  - "GameBuildRAG Synthesis 09 (Elemental & Status); Lars Doucet Status Stacking Algorithm"
starting_numbers:
  max_base_elements: 4
  status_tick_interval_sec: 0.5
  default_burn_duration_sec: 4.0
  max_stacks_default: 5
---

## Bài toán & Bối cảnh
Hệ thống nguyên tố & trạng thái (Burn, Freeze, Shock, Poison) dễ biến thành ác mộng bảo trì nếu mỗi hiệu ứng tự sửa trực tiếp `speed` hay `damage` trên nhân vật, dẫn tới bug tốc độ bị kẹt vĩnh viễn ở `0` khi hết Slow, hoặc bùng nổ tổ hợp `N×N` khi thêm nguyên tố thứ 5.

## Mẫu thiết kế chuẩn (Pattern: StatusEffectSO + StatModifier Aggregator + Bounded Reaction Matrix)
- **Quản lý Stat qua `StatAggregator` (Plain C#):** Không cho Status tự cộng/trừ `moveSpeed -= 2f` trực tiếp! Thay vào đó, `StatusController` lưu danh sách các status đang hoạt động (`ActiveStatus`), và hàm tính chỉ số tổng hợp lại từ `BaseStat * Product(Multipliers) + Sum(FlatModifiers)` mỗi khi có status thêm/hết hạn.
- **4 Quy tắc chồng lớp (`StackPolicy`) tường minh trên từng `StatusEffectSO`:**
  1. `Refresh`: làm mới thời gian hết hạn (1 instance).
  2. `StackIntensity`: tăng số tầng `stacks` (tối đa `maxStacks`) và làm mới timer.
  3. `Independent`: tồn tại nhiều instance độc lập (VD: nhiều nguồn độc khác nhau).
  4. `IgnoreIfPresent` / `Replace`: giữ cái mạnh hơn hoặc bỏ qua.
- **Ma trận phản ứng giới hạn (`ReactionTableSO`):** Khống chế số nguyên tố gốc ở `3–4` loại (VD: Lửa, Băng, Sét, Độc) với bảng tra cặp `(ElementA, ElementB) -> ReactionOutcomeSO` (tiêu hao aura + phát hiệu ứng phụ), **có Internal Cooldown ngắn** để tránh nổ chuỗi vô tận trong 1 frame.

```csharp
// Plain C# status stacking & expiration tick skeleton
public enum StackPolicy { Refresh, StackIntensity, Independent }

public sealed class ActiveStatusInstance
{
    public readonly string StatusId;
    public int Stacks;
    public float RemainingSec;
    public float NextTickInSec;

    public ActiveStatusInstance(string id, float duration, float tickInterval)
    {
        StatusId = id;
        Stacks = 1;
        RemainingSec = duration;
        NextTickInSec = tickInterval;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Quái bị dính 2 chiêu Slow xong hết hiệu ứng lại chạy nhanh hơn hoặc đứng yên mãi | Mỗi hiệu ứng tự trừ/cộng thẳng biến `moveSpeed` rồi cộng trả lại khi hết giờ (sai thứ tự nhân chia) | Tính lại stat cuối từ `BaseStat` cộng/nhân qua danh sách `ActiveStatus` mỗi khi status đổi |
| Hai phản ứng nguyên tố kích hoạt qua lại tạo vòng lặp nổ vô tận làm treo game | Reaction A sinh ra Aura B rồi Aura B lại kích Reaction A ngay trong cùng frame | Tiêu thụ aura khi kích phản ứng và đặt `reactionCooldown` (`0.2–0.5s`) cho từng cặp thực thể |
| Quái chết trước khi hết status nhưng hiệu ứng hạt/tick vẫn chạy tiếp trên xác | Không dọn `ActiveStatus` và trả VFX về pool trong `OnDeath()` / `OnDisable()` | Gọi `ClearAllStatuses()` khi chết hoặc tái sử dụng từ `ObjectPool` |

## Thông số khởi điểm & Kiểm chứng
- Giữ `<= 4` nguyên tố chính (`<= 6` phản ứng cặp) cho dự án indie 2D để kịp cân bằng và vẽ VFX phân biệt màu sắc rõ ràng.
- **Tiêu chí test:** Áp chồng 2 hiệu ứng Slow (-30% và -50%) lên quái rồi hết hạn lần lượt — tốc độ phải trả về chính xác `100%` giá trị gốc ban đầu.
