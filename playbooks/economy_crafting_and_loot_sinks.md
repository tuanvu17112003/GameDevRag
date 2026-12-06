---
doc_id: pb_economy_crafting_and_loot_sinks
title: "Game Economy: Sink/Faucet Balance, Crafting & Anti-Exploit (Unity 6000.3)"
domain: rpg_systems
subtopics: [economy_crafting, sink_and_faucet, recipe_graph, loot, inflation]
engine_scope: agnostic
unity_version: "agnostic"
render_pipeline: none
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gd_06_progression_systems_rpg_stats_items_and_economy, cur_gbr_12_economy_crafting]
sources:
  - "GameDocs 06; GameBuildRAG Synthesis 12 (Economy & Crafting)"
starting_numbers:
  vendor_sell_to_buy_ratio: 0.25
  renewable_base_flasks: 2
  max_inventory_trash_rate: 0.2
---

## Bài toán & Bối cảnh
Kinh tế game RPG offline hay gặp 3 vấn đề: người chơi tích 999.999 vàng ở giữa game vì không có chỗ tiêu (**Mudflation**), mua nguyên liệu ở shop rồi chế đồ bán lại lời vô hạn (**Infinite Gold Exploit**), hoặc tiếc bình máu hữu hạn đến mức tự làm mình kẹt game ở màn Boss.

## Mẫu thiết kế chuẩn (Pattern: Faucet-Sink Ledger + RecipeSO Validation + Renewable Baseline)
- **Cân bằng Nguồn vào (Faucet) và Cửa xả (Sink):** Mọi nguồn tiền/tài nguyên rơi từ quái/rương phải đi kèm cửa xả định kỳ (nâng cấp trang bị tăng bậc, mua nguyên liệu hiếm, đầu tư nâng cấp làng/trại, sửa đồ hoặc vé thử thách).
- **Chặn lỗ hổng chế đồ bằng Unit Test dữ liệu (`RecipeSO`):** Thiết lập tỉ lệ giá bán lại vật phẩm `sellPrice <= 0.25–0.35 * buyPrice`. Luôn chạy kiểm tra tự động bảo đảm `craftedItem.sellPrice < Sum(ingredient.effectiveCost)` trên toàn bộ bảng `RecipeSO`.
- **Hồi máu nền tảng tái tạo (`Renewable Baseline`) + Loot có chọn lọc:** Cho người chơi bình máu tái nạp tại điểm nghỉ (hoặc hồi theo số đòn đánh quái) để không ngại dùng, còn thuốc mua/rơi chỉ là phần thưởng cộng thêm; giảm lượng rác `+1%` tràn túi bằng đồ có công dụng/thuộc tính khác biệt rõ ràng.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Lỗ hổng cày tiền vô hạn: mua da + sắt về chế giáp bán lại có lời | Đặt giá bán đồ chế tạo lớn hơn tổng giá mua nguyên liệu từ NPC | Đặt `sellPrice <= 0.25–0.35 * buyPrice` và thêm NUnit validator kiểm tra mọi `RecipeSO` |
| Giữa game dư hàng trăm nghìn vàng không có gì đáng mua | Lượng vàng rơi tăng liên tục trong khi cửa hàng không có mục tiêu tiêu tiền cấp cao | Thêm các sink lặp lại hoặc mục tiêu dài hạn (nâng cấp hub, reroll thuộc tính, mở rộng kho) |
| Túi đồ đầy 50 thanh kiếm rác chỉ chênh nhau 1 điểm sát thương | Đẻ đồ ngẫu nhiên số lượng lớn thay vì thiết kế trang bị khác biệt lối chơi | Rơi ít đồ hơn hoặc rơi nguyên liệu nâng cấp; đặt vũ khí độc bản vào rương/boss/cửa hàng |
| Người chơi tích trữ 99 bình máu không dám uống vì sợ thiếu | Toàn bộ hồi phục đều là vật phẩm tiêu hao hữu hạn đắt đỏ | Cung cấp bình hồi máu tái nạp miễn phí tại trại/đền (hoặc nạp qua combat) |

## Thông số khởi điểm & Kiểm chứng
- `vendor_sell_to_buy_ratio = 0.25` (hoặc tối đa `0.35`).
- **Tiêu chí test:** Chạy NUnit test quét toàn bộ asset `RecipeSO` và `ItemSO` trong project — **0 công thức** nào có `Output.SellPrice >= Sum(Input.BuyPrice)`.
