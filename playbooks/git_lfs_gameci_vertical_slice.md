---
doc_id: pb_git_lfs_gameci_vertical_slice
title: "Git LFS, GameCI, Vertical Slice & Scope Management (Unity 6000.3)"
domain: production_shipping
subtopics: [git_lfs, force_text, gameci, vertical_slice, scope_management, playtesting]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_04_production_and_testing, cur_gbr_19_production_ops, cur_gd_09_2d_topdown_rpg_production_architecture_and_playtesting]
sources:
  - "Unity Blog: Version Control Best Practices; GameCI Docs; GameBuildRAG Synthesis 04 & 19"
starting_numbers:
  vertical_slice_target_playtime_min: 25
  playtest_observation_min: 15
---

## Bài toán & Bối cảnh
Nhiều dự án Unity solo/indie gãy giữa chừng do 3 lỗi quy trình: quên bật `Force Text` + Git LFS làm hỏng file `.unity` scene và phình repo hàng GB; ôm đồm xây 10 vùng đất khi gameplay 30 giây đầu còn chưa chứng minh được là vui; hoặc sửa lỗi dựa trên cảm tính mà không quan sát người lạ chơi thử.

## Mẫu thiết kế chuẩn (Pattern: Clean Git + Timeboxed Vertical Slice + Observation Playtest)
- **Chuẩn Git cho Unity từ Commit đầu tiên:**
  - `Project Settings -> Editor`: bật **`Version Control Mode = Visible Meta Files`** và **`Asset Serialization Mode = Force Text`**.
  - `.gitignore`: loại bỏ `Library/`, `Temp/`, `Obj/`, `Builds/`, `Logs/`, `UserSettings/`.
  - `.gitattributes` + **Git LFS**: track toàn bộ file nhị phân lớn (`.png`, `.psd`, `.aseprite`, `.wav`, `.ogg`, `.mp3`, `.ttf`, `.otf`, `.fbx`), **tuyệt đối không** đẩy `.meta` vào LFS (`.meta` là text nhẹ!).
- **Thứ tự chứng minh sản phẩm (Razor -> Micro-Loop -> Vertical Slice):**
  1. *Greybox Micro-Loop (1–2 tuần):* 1 phòng trắng, 1 Player, 1 Quái, 0 art — chứng minh 30 giây di chuyển + đánh nhau đã tay.
  2. *Vertical Slice (20–30 phút chơi trọn vẹn):* 1 thị trấn nhỏ + 1 nhánh overworld + 1 dungeon + 1 boss + lưu/tải + âm thanh + UI hoàn chỉnh để đo chi phí làm nội dung thật trước khi nhân rộng.
- **GameCI & Build sớm:** Thiết lập build Windows/Linux tự động (hoặc script BuildPipeline) ngay từ tháng đầu để bắt sớm lỗi thiếu scene trong `Build Settings` hay code `#if UNITY_EDITOR` lọt vào bản build.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Kéo code về mở scene thấy mất toàn bộ script/sprite gắn trên Prefab ("Missing Script") | Quên commit file `.meta` đi kèm asset hoặc bỏ sót `Visible Meta Files` | Bật `Visible Meta Files` + `Force Text` và luôn commit cặp `asset + asset.meta` cùng lúc |
| Dự án làm 8 tháng có 10 map dở dang nhưng không có bản nào chơi liền mạch được | Xây chiều rộng nội dung trước khi khóa được 1 **Vertical Slice** khép kín | Dừng mở rộng, hoàn tất 1 lát cắt dọc `20–30` phút từ menu vào game tới đánh boss |
| Playtest toàn ngồi giải thích cho bạn bè cách bấm nút rồi tưởng game mình dễ hiểu | Can thiệp chỉ dẫn khi quan sát playtester | Giữ im lặng ghi chép điểm người chơi ngập ngừng/chết oan để sửa màn chơi & UI |

## Thông số khởi điểm & Kiểm chứng
- Mọi tính năng mới muốn thêm vào scope phải vượt qua bài kiểm tra: *"Nó có nuôi trực tiếp Core Loop và làm được trong ngân sách tuần không?"*
- **Tiêu chí test:** Clone repo sang thư mục mới sạch (`git clone` không có `Library/`), mở bằng Unity `6000.3` và chạy Build thành công không thiếu `.meta` hay lỗi compile.
