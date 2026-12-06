---
doc_id: pb_skill_ability_system_data_driven
title: "Data-Driven Skill & Ability System: Cooldowns, Resources & Synergy (Unity 6000.3)"
domain: rpg_systems
subtopics: [skill_design, ability_system, cooldown, resource_economy, scriptableobject]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_08_skill_ability_system, p0_skill_unity_so_arch]
sources:
  - "GameBuildRAG Synthesis 08 (Skill & Ability System); Diablo IV/PoE/Riot Design Notes"
starting_numbers:
  global_cooldown_sec: 0.12
  core_skill_cooldown_sec: 4.0
  ultimate_cooldown_sec: 16.0
  max_active_slots: 4
---

## Bài toán & Bối cảnh
Hệ thống kỹ năng RPG viết bằng `switch (skillId)` cứng trong code sẽ phình to mất kiểm soát khi thêm 20–50 chiêu thức, cộng dồn modifier cooldown sai, hoặc tạo ra 1 kỹ năng quá mạnh khiến người chơi spam mãi 1 nút (dominant strategy).

## Mẫu thiết kế chuẩn (Pattern: AbilityDefinitionSO + Plain C# Cooldown/Executor + Effect Modules)
- **Tách Định nghĩa (`AbilitySO`) khỏi Trạng thái chạy (`AbilitySlotRuntime`):**
  - `AbilitySO`: tên, icon, `cooldownSec`, `resourceCost`, `castLockSec`, danh sách các `AbilityEffectSO` (lướt, bắn tia, gây hiệu ứng, buff) — **chỉ đọc**.
  - `AbilitySlotRuntime` (Plain C#): giữ `nextReadyTime`, `currentCharges`, kiểm tra đủ resource & hết cooldown, trả sự kiện cập nhật HUD.
- **Phân biệt 2 lớp Cooldown:** Global action lock ngắn (`0.10–0.18s` cho game 2D tốc độ nhanh để không spam 2 chiêu 1 frame) + Cooldown riêng từng chiêu. Tránh đặt Global Cooldown kiểu MMO `1.5s` trong game hành động 2D.
- **Thiết kế chống Spam 1 chiêu (Synergy & Opportunity Cost):** Chia slot theo vai trò (Đòn chính nạp tài nguyên / Skill di chuyển né đòn / Skill khống chế / Skill dồn sát thương tiêu hao tài nguyên) hoặc thưởng combo khi kết hợp 2 loại chiêu khác nhau.

```csharp
// Plain C# runtime ability slot decoupled from Unity MonoBehaviour
public sealed class AbilitySlotRuntime
{
    public readonly string AbilityId;
    public readonly float CooldownDuration;
    public readonly int ResourceCost;
    private float _readyAtTime;

    public AbilitySlotRuntime(string id, float cooldown, int cost)
    {
        AbilityId = id;
        CooldownDuration = cooldown;
        ResourceCost = cost;
    }

    public bool CanCast(float now, int currentResource)
        => now >= _readyAtTime && currentResource >= ResourceCost;

    public float RemainingCooldown(float now) => _readyAtTime > now ? _readyAtTime - now : 0f;

    public void MarkCast(float now, float cooldownMultiplier = 1f)
        => _readyAtTime = now + (CooldownDuration * cooldownMultiplier);
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Hai kỹ năng cùng loại dùng chung một `AbilitySO` bị nhảy chung cooldown | Lưu `remainingCooldown` trực tiếp trên asset `ScriptableObject` | Lưu toàn bộ timer cooldown trong `AbilitySlotRuntime` (Plain C#) tạo mới theo từng nhân vật |
| Chiêu thức cảm giác chậm chạp, sượng tay khi chiến đấu 2D nhanh | Bê nguyên Global Cooldown `1.0–1.5s` của game MMO vào ARPG 2D | Giữ cast lock ngắn (`0.08–0.15s`) và dùng cooldown riêng từng chiêu + input buffering |
| Người chơi chỉ dùng đúng 1 chiêu mạnh nhất suốt cả game | Thiếu hệ thống tài nguyên giới hạn hoặc chiêu đó quá đa năng không có nhược điểm | Gắn chi phí tài nguyên / hồi chiêu / độ trễ rõ rệt và thiết kế nhóm quái khắc chế buộc đổi chiến thuật |

## Thông số khởi điểm & Kiểm chứng
- Số slot kích hoạt gọn cho gamepad/keyboard: `4` nút chính (`Attack`, `Dash`, `Skill 1`, `Skill 2/Ult`).
- **Tiêu chí test:** Trang bị cùng 1 `AbilitySO` cho 2 thực thể (hoặc 2 slot) — kích hoạt slot 1 không làm nhảy cooldown của slot 2; giảm HP resource dưới `cost` thì `CanCast` trả `false`.
