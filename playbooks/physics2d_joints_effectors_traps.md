---
doc_id: pb_physics2d_joints_effectors_traps
title: "Physics2D Joints, Effectors & Rigidbody2D.Slide (Unity 6000.3)"
domain: movement_physics
subtopics: [physics2d, joint2d, effector2d, rigidbody2d_slide, traps, puzzles]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_gbr_16_component_usage]
sources:
  - "Unity 6000.3 Manual & Scripting API: Rigidbody2D.Slide, Joint2D, Effector2D"
starting_numbers:
  slide_max_iterations: 4
  conveyor_surface_speed: 3.5
  buoyancy_drag: 4.0
---

## Bài toán & Bối cảnh
Ngoài di chuyển cơ bản, màn chơi 2D Top-Down thường có bẫy băng chuyền, vùng gió/dòng nước cuốn, cửa nặng gắn bản lề hoặc xích kéo đẩy vật lý, và nhu cầu di chuyển kinematic mượt mà men theo tường chéo không cần phải viết tay thuật toán cast-and-slide.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Unity 6 `Rigidbody2D.Slide` cho Kinematic Controller:** Thay vì tự viết `Physics2D.Cast` nhiều bước để trượt dọc tường góc chéo, với `Rigidbody2D` ở chế độ `Kinematic`, có thể cấu hình `Rigidbody2D.SlideMovement` (cho phép chỉnh `maxIterations`, `surfaceSlideAngle`, `gravity = zero`) và gọi `rb.Slide(velocity, Time.fixedDeltaTime, slideMovement)` trong `FixedUpdate()`.
- **Effector2D cho môi trường tương tác:** Dùng `AreaEffector2D` (vùng gió/nước chảy đẩy nhẹ), `SurfaceEffector2D` (băng chuyền), hoặc `PointEffector2D` (vùng hút/lốc xoáy hoặc lực nổ đẩy tỏa tròn) gắn `Collider2D` có `Used By Effector = true`.
- **Joint2D cho cơ cấu cửa & xích puzzle:** Dùng `HingeJoint2D` (cửa xoay/bẫy con lắc), `SpringJoint2D` (cửa bật đóng lại sau khi buông công tắc), `DistanceJoint2D` (dây xích kéo vật nặng). Lưu ý không cho vật nối Joint va chạm ngược với chính khung cửa bằng Layer Collision Matrix hoặc `Enable Collision = false` trên Joint.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Collider gắn `AreaEffector2D` không đẩy nhân vật dù nhân vật đi xuyên qua | Quên bật `Used By Effector` trên `Collider2D` hoặc thiếu `Is Trigger = true` cho `AreaEffector2D` | Bật `Used By Effector = true` (và `Is Trigger = true` đối với Area/Point Effector) và kiểm tra `Collider Mask` |
| Nhân vật dùng `SurfaceEffector2D` không trượt | `SurfaceEffector2D` yêu cầu va chạm vật lý thật (`Is Trigger = false`) và mặt tiếp xúc đúng góc | Tắt `Is Trigger` trên băng chuyền, chỉnh `Speed` và `Force Scale` phù hợp khối lượng `Rigidbody2D` |
| Hai vật gắn `HingeJoint2D` rung giật điên cuồng | `Enable Collision` bật khiến collider hai đầu khớp đè lên nhau hoặc `mass` chênh lệch 100x | Tắt `Enable Collision` trên Joint và giữ tỉ lệ `mass` giữa các thân nối nhau trong khoảng `1:1` đến `1:5` |
| Dùng `PlatformEffector2D` trong game Top-Down 3/4 làm kẹt khi đi từ dưới lên | `PlatformEffector2D` sinh ra cho game 2D side-view nhảy từ dưới lên | Trong Top-Down 3/4 chỉ dùng cho cầu thang/gờ nhảy một chiều rõ rệt; tránh gắn lên tường thường |

## Thông số khởi điểm & Kiểm chứng
- `Rigidbody2D.SlideMovement` trong Top-Down: `gravity = Vector2.zero`, `maxIterations = 4`, `surfaceAnchor = Vector2.zero`.
- **Tiêu chí test:** Đi vào vùng `AreaEffector2D` nhận đúng lực đẩy mà vẫn điều khiển thoát ra được; vật nối `SpringJoint2D` kéo ra rồi thả hồi vị trí êm không rung lắc vô hạn.
