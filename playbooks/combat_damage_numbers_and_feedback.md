---
doc_id: pb_combat_damage_numbers_and_feedback
title: "Damage Numbers, Hit Feedback & Enemy vs Player Attribution (Unity 6000.3)"
domain: combat_feel
subtopics: [damage_numbers, floating_text, hit_feedback, textmeshpro, object_pool, accessibility, worldspace]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_14_damage_numbers, cur_ul_12_ui_toolkit_ugui_hud_menus_and_gamepad_navigation_f381b7]
sources:
  - "Unity 6000.3 Manual & API: UnityEngine.Pool.ObjectPool<T>, TMPro.TMP_Text.SetText, Renderer.SetPropertyBlock"
  - "Shipped Case Synthesis (GameBuildRAG 14_damage_numbers): Hades, Diablo III/IV, Borderlands, Cobo; Xbox Accessibility Guideline 103"
starting_numbers:
  merge_window_sec: 0.35
  popup_lifetime_sec: 0.8
  fade_tail_ratio: 0.3
  crit_scale_multiplier: 1.5
  crit_pop_sec: 0.12
  max_popups_per_target: 12
  max_popups_global: 32
  compact_threshold: 100000
---

## Bài toán & Bối cảnh
Khi đòn đánh trúng mục tiêu trong game 2D Top-Down RPG, số sát thương bay ra sai cách sẽ gây đống chữ chồng chéo, tụt FPS vì cấp phát `string`/`Canvas.BuildBatch`, tạo `Material (Instance)` leak, và khiến người chơi không phân biệt nổi **sát thương mình gây ra trên Enemy** với **sát thương Player đang phải chịu**.

## Mẫu thiết kế chuẩn (Pattern: Struct Event + Pooled World-Space TMP + 3-Channel Attribution)
- **Tách kênh hiển thị giữa Enemy và Player (*Attribution*):**
  - **Số là kênh thứ yếu:** Phản hồi tức thì luôn đến trước qua `Hit Flash` (`MaterialPropertyBlock` `0.08s`), `Hitstop` (`35–85ms`), knockback và SFX; số popup chỉ để xác nhận lượng sát thương.
  - **Enemy bị đánh:** Chớp trắng `MaterialPropertyBlock` + số popup bay lên từ điểm trúng trên `Sorting Layer = WorldUI`, xếp lệch theo lane vòng tròn tránh đè nhau; màu theo nguyên tố/loại sát thương; **Crit** phóng scale `×1.5` trong `0.12s` đầu, chữ đậm/to hơn và **không gộp** vào hit thường; DOT/AoE nhiều tick nhanh gộp theo `(targetId, damageType)` trong `0.25–0.6s` (khởi điểm `0.35s`), đóng số đang gộp khi Enemy chết.
  - **Player trúng đòn:** Phân biệt tách bạch bằng **3 kênh độc lập (tuân thủ XAG 103)**: (1) Màu cảnh báo riêng (đỏ/cam) kèm tiền tố `-` (ví dụ `-18`) và hướng nảy riêng (hoặc cho phép tắt/bật theo loại trong Settings), (2) Nhấp nháy alpha I-Frames (`0.65s`) + `CinemachineImpulseSource` nhẹ, (3) Thanh máu `Canvas_HUD_Dynamic` giật/trượt trễ để đọc chính xác thay vì đọc số bay giữa giao tranh.
  - **Trạng thái phi-sát-thương:** `Heal` dùng dấu `+` bay êm lên; `Block/Resist` kèm icon khiên; `MISS` lắc ngang nhẹ không phóng to. Không thu chữ dưới ngưỡng đọc được khi fade — chỉ giảm alpha ở `30%` cuối.
- **Triển khai hiệu năng Unity `6000.3`:**
  - Dùng **World-Space `TextMeshPro` Mesh** (không bọc mỗi popup một `Canvas`), dùng chung **1 `TMP_FontAsset` static subset + 1 Material**, đổi màu qua **vertex color**.
  - Quản lý bằng `UnityEngine.Pool.ObjectPool<DamagePopup>` đặt dưới `PopupRoot` (tuyệt đối **không parent vào Enemy/Player**), cập nhật vị trí/scale/alpha trong **1 vòng `LateUpdate()`** của Manager, định dạng số vào `StringBuilder` tái sử dụng rồi gọi `TMP_Text.SetText(sb)`.

```csharp
// Plain C# event struct & pooled World-Space TMP_Text adapter (Unity 6000.3)
using System.Globalization;
using System.Text;
using TMPro;
using UnityEngine;
using UnityEngine.Pool;

public enum DamageTargetFaction : byte { Enemy, Player }
public enum DamageHitKind : byte { Normal, Crit, Dot, Heal, Block, Miss }

public readonly struct DamagePopupEvent
{
    public readonly int Amount;
    public readonly DamageHitKind Kind;
    public readonly DamageTargetFaction Faction;
    public readonly Vector2 WorldPos;
    public readonly int TargetId;

    public DamagePopupEvent(int amount, DamageHitKind kind, DamageTargetFaction faction, Vector2 worldPos, int targetId)
    {
        Amount = amount;
        Kind = kind;
        Faction = faction;
        WorldPos = worldPos;
        TargetId = targetId;
    }
}

public sealed class DamagePopupPresenter
{
    private readonly StringBuilder _sb = new(16);

    public void BindText(TMP_Text label, int amount, DamageHitKind kind, DamageTargetFaction faction, Color tint)
    {
        _sb.Clear();
        if (kind == DamageHitKind.Miss) _sb.Append("MISS");
        else if (kind == DamageHitKind.Heal) { _sb.Append('+'); AppendCompact(_sb, amount); }
        else
        {
            if (faction == DamageTargetFaction.Player) _sb.Append('-');
            AppendCompact(_sb, amount);
        }
        label.color = tint;
        label.SetText(_sb);
    }

    private static void AppendCompact(StringBuilder sb, int value)
    {
        if (value >= 100000) sb.Append((value / 1000f).ToString("0.#", CultureInfo.InvariantCulture)).Append('K');
        else sb.Append(value);
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Popup biến mất giữa chừng ngay khi Enemy chết | Spawn popup làm child (`transform.parent`) của Enemy, khi Enemy `SetActive(false)` kéo chết luôn popup | Spawn tại `worldPos` dưới `PopupRoot` độc lập trong `ObjectPool<T>` và chỉ giữ reference mềm bằng Manager |
| Đánh một bầy quái gây GC spike và hàng chục `Material (Instance)` leak | Nối chuỗi `text = $"-{dmg}"` hoặc sửa `renderer.material`/tạo 1 `Canvas` riêng mỗi popup | Dùng World-Space `TMP` chung 1 Material + đổi màu bằng `TMP_Text.color`, formatter qua `StringBuilder` + `TMP_Text.SetText(...)` và hit-flash qua `MaterialPropertyBlock` |
| Giao tranh loạn không phân biệt nổi mình mất máu hay quái mất máu | Hiện popup cùng màu, cùng hướng bay hoặc chỉ đổi mỗi màu (vi phạm accessibility mù màu) | Kết hợp **3 kênh độc lập**: tiền tố/icon (`-` cho Player, `+` cho Heal, icon khiên/`MISS`), scale/độ đậm Crit `×1.5`, và HUD + I-Frames nhấp nháy trên Player |
| Kỹ năng AoE/DOT spam 50–100 số cùng lúc gây tụt FPS | Không gộp tick nhanh và không chặn trần popup đồng thời | Gộp tick cùng `(targetId, kind)` trong cửa sổ `0.35s` (tách Crit riêng), giới hạn cứng `maxSize` (`~12/target`, `~32` toàn màn hình) |

## Thông số khởi điểm & Kiểm chứng
- Cửa sổ gộp hit thường/DOT: `0.35s` (Crit luôn tách riêng); đóng popup đang gộp khi mục tiêu chết; `lifetime = 0.8s`, giảm alpha ở `30%` cuối; cap `12/target` và `32` toàn màn hình; rút gọn `K/M` từ `>= 100.000`.
- **Tiêu chí test Play Mode:** (1) Đánh Crit + DOT cùng lúc khi quái vừa chết — số không biến mất sớm và không đè chồng lên nhau; (2) Player trúng đòn vừa thấy `-damage`/flash HUD + I-Frames rõ ràng vừa không nhầm với damage lên Enemy; (3) Mở Profiler xác nhận `Canvas.BuildBatch` không nhảy vọt và zero `Material (Instance)` mới.
