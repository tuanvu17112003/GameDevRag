---
doc_id: pb_rpg_stats_damage_formulas_balance
title: "RPG Stats, Hyperbolic Damage Formulas & Progression Curves (Unity 6000.3)"
domain: rpg_systems
subtopics: [game_balance, damage_formula, hyperbolic, progression, xp_curve, prd]
engine_scope: agnostic
unity_version: "agnostic"
render_pipeline: none
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gd_05_game_balancing_math_combat_formulas_and_spreadsheets, cur_gbr_11_progression_balance_formulas]
sources:
  - "GameDocs 05_game_balancing_math; GameBuildRAG Synthesis 11; Ian Schreiber; Keith Burgun"
starting_numbers:
  armor_constant_k: 100.0
  grunt_hits_to_kill_target: 4
  elite_hits_to_kill_target: 12
  player_survival_hits_target: 4
  damage_variance_min: 0.9
  damage_variance_max: 1.1
---

## Bài toán & Bối cảnh
Chọn bừa con số `HP/ATK/DEF` dẫn tới thảm họa toán học quen thuộc: giáp trừ thẳng (`ATK - DEF`) làm vũ khí đánh nhanh gây đúng `1` sát thương rồi bỗng nhảy vọt lên `10x` khi nâng cấp; hoặc giảm `%` tuyến tính tiến tới `95%` khiến nhân vật bất tử; còn tỉ lệ crit thuần túy `20%` hay bị chuỗi trượt 12 phát liên tiếp gây cảm giác gian lận.

## Mẫu thiết kế chuẩn (Pattern: Plain C# Damage Pipeline + HTK Anchoring + PRD)
- **Công thức Giáp Hyperbolic (`ATK * K / (K + DEF)`):** Khi `DEF = K` (`100`), sát thương giảm `50%` (Effective HP tăng tuyến tính đều theo `DEF`, **không bao giờ bất tử** và không biến vũ khí tốc độ nhanh thành `1 dmg`).
- **Neo cân bằng theo `Hits-To-Kill (HTK)` trong bảng tính trước khi vào Unity:** Chọn mục tiêu: lính thường chết sau `3–5` đòn, quái tinh anh `10–16` đòn, người chơi chịu được `3–5` đòn. Từ đó suy ngược `MonsterHP` và `PlayerATK` theo từng cấp độ, lưu thành `AnimationCurve` hoặc bảng CSV/SO.
- **Pseudo-Random Distribution (PRD) cho Crit/Proc:** Thay vì tung xúc xắc độc lập, tăng dần xác suất sau mỗi lần trượt và reset khi trúng để tránh chuỗi xui cực đoan.
- **Mọi chỉ số đều có ích (Chống Dump Stat):** Đảm bảo mọi stat gốc (`Might`, `Agility`, `Focus`, `Vitality`) đều có tác dụng phụ cho nhiều lối build, kết hợp **mở khóa ngang** (chiêu mới, đổi nhịp đánh) song song tăng chỉ số dọc.

```csharp
// Plain C# Hyperbolic Armor + Damage Variance solver
public static class CombatMath
{
    public static int ComputeDamage(float rawAttack, float defense, float armorConstantK = 100f, float variance = 1f)
    {
        float safeDef = defense < 0f ? 0f : defense;
        float mitigation = armorConstantK / (armorConstantK + safeDef);
        int dmg = UnityEngine.Mathf.RoundToInt(rawAttack * mitigation * variance);
        return dmg < 1 ? 1 : dmg;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Nâng cấp kiếm +5 ATK làm sát thương tăng từ `1` lên `6` (600%) | Dùng công thức trừ thẳng `Damage = ATK - DEF` | Chuyển sang công thức Hyperbolic `ATK * K / (K + DEF)` |
| Quái giữa game thành "bao cát" phải chém 25 phát mới chết | Đặt `HP` tăng theo hàm mũ trong khi `ATK` tăng tuyến tính không đối chiếu bảng HTK | Neo toàn bộ bảng level 1..Max theo mục tiêu **HTK (`3–5` grunt)** |
| Người chơi luôn cộng 100% vào một stat duy nhất ("Dump Stat") | Các stat còn lại vô dụng với lớp nhân vật đang chơi | Gắn lợi ích đa dụng cho từng stat và giới hạn giá trị biên |
| Lên cấp chỉ thấy `+2 HP, +1 ATK` cùng lúc quái cũng tăng y hệt ("Treadmill Illusion") | Lạm phát số dọc thuần túy không đổi cảm giác chơi | Giữ mức tăng dọc vừa phải và gắn các mốc level với mở khóa cơ chế/chiêu thức mới |

## Thông số khởi điểm & Kiểm chứng
- Biến thiên sát thương nhẹ: `0.90–1.10` (chỉ dao động `±10%` để người chơi dự đoán được số đòn kết liễu).
- **Tiêu chí test:** Unit test công thức `ComputeDamage`: `DEF = 0 -> 100%`, `DEF = K -> 50%`, `DEF = 10*K -> >0` không bao giờ ra `0` hoặc số âm.
