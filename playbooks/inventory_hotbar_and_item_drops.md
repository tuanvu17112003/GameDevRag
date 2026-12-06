---
doc_id: pb_inventory_hotbar_and_item_drops
title: "Inventory, Drag-Drop UI, Hotbar & World Item Drops (Unity 6000.3)"
domain: rpg_systems
subtopics: [inventory, hotbar, drag_and_drop, item_drops, scriptableobject]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_08_rpg_systems_inventory_dialogue_quests_save, cur_gbr_17_rpg_ui_patterns]
sources:
  - "UnityLessonDocs 08; GameBuildRAG Synthesis 17 (RPG UI Patterns)"
starting_numbers:
  default_inventory_slots: 24
  default_hotbar_slots: 6
  drop_pickup_unlock_delay_sec: 0.5
---

## Bài toán & Bối cảnh
Hệ thống túi đồ nếu gán logic dữ liệu thẳng lên các ô UI (`InventorySlotUI`) sẽ bị mất hết vật phẩm khi đóng/mở panel hoặc đổi scene; vật phẩm vứt ra đất bị nhân vật nhặt lại ngay lập tức trong cùng 1 frame; và thao tác kéo-thả bằng chuột khó tương thích tay cầm.

## Mẫu thiết kế chuẩn (Pattern: Plain C# InventoryModel + Thin UI Slot Views)
- **Plain C# `InventoryModel` tách khỏi UI:** Chứa mảng `ItemStack[]` (`itemId`, `quantity`), sự kiện `OnSlotChanged(int index)` và toàn bộ hàm `TryAdd`, `MoveOrSwap(fromIdx, toIdx)`, `SplitStack`, `Consume`. Dữ liệu giữ nguyên kể cả khi Canvas Inventory đang tắt hoàn toàn.
- **UI View chỉ vẽ & gửi ý định (`InventorySlotView`):** Đọc `ItemDatabaseSO` bằng `itemId` để lấy sprite/tên; hỗ trợ cả kéo-thả chuột (`IBeginDragHandler`, `IDragHandler`, `IDropHandler` kèm icon ghost nằm trên lớp Canvas riêng bỏ `Raycast Target`) lẫn chọn-rồi-đặt (`Select -> Move/Swap`) bằng phím/gamepad.
- **World Item Drop an toàn:** Khi vứt đồ ra đất, spawn với offset nhỏ theo hướng nhìn (`0.8U`), bật hiệu ứng nảy theo trục Y giả lập, và đặt `pickupUnlockTime = Time.time + 0.5f` để người chơi không hút lại ngay vào túi.

```csharp
// Plain C# Inventory stack swap / merge core
public sealed class InventorySlotData
{
    public string ItemId = "";
    public int Quantity;
    public bool IsEmpty => string.IsNullOrEmpty(ItemId) || Quantity <= 0;

    public void Clear() { ItemId = ""; Quantity = 0; }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Đóng mở túi đồ hoặc chuyển cảnh làm mất sạch vật phẩm | Lưu dữ liệu item trực tiếp trong UI Prefab của Canvas hoặc `InventorySlotUI` bị destroy | Lưu toàn bộ mảng `ItemStack` trong Plain C# `InventoryModel` nằm ở `Persistent_Gameplay` |
| Vừa bấm vứt vật phẩm xuống đất lại tự động nhặt vào túi ngay lập tức | Trigger nhặt đồ quét trùng ngay collider vừa spawn của item drop | Spawn lệch ra ngoài bán kính nhặt và đặt `pickupUnlockTime = Time.time + 0.5f` |
| Kéo icon vật phẩm đi thì bị che bởi ô slot khác hoặc kẹt không thả được | Ghost drag icon bật `Raycast Target = true` chặn sự kiện `IDropHandler` phía dưới | Tắt `Raycast Target = false` trên ghost icon và đặt ở Canvas overlay trên cùng |

## Thông số khởi điểm & Kiểm chứng
- Khóa `pickupUnlockTime = 0.5s` cho đồ vứt ra; kích thước stack mặc định khai báo trên `ItemSO.maxStack`.
- **Tiêu chí test:** Unit test `InventoryModel`: thêm vượt `maxStack` tự tách sang ô trống; hoán đổi 2 ô cùng loại tự gộp đến `maxStack`; vứt đồ ra đất không bị hút lại trong `0.4s` đầu.
