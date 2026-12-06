---
doc_id: pb_urp_2d_lighting_shadows_shaders
title: "URP 2D Lighting, ShadowCaster2D & Shader Graph 17 (Unity 6000.3)"
domain: rendering_vfx_audio
subtopics: [light2d, renderer2d_data, sprites_lit_default, shadowcaster2d, shader_graph, post_processing]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_07_urp_2d_lighting_shaders_vfx, cur_gbr_21_art_audio_animation_deep]
sources:
  - "Unity 6000.3 URP 2D Manual: Light 2D, Renderer2DData, Shader Graph 17"
starting_numbers:
  global_ambient_intensity: 0.45
  player_torch_outer_radius: 5.5
  bloom_threshold: 1.15
  bloom_intensity: 0.35
---

## Bài toán & Bối cảnh
Áp dụng ánh sáng 2D trong URP rất dễ khiến toàn màn hình tối đen như mực, đèn không chiếu vào tilemap hoặc nhân vật, bóng đổ cắt lem nhem xuyên qua đầu nhân vật, hoặc bật Bloom làm lóe mờ hết cả UI/mặt sàn sáng.

## Mẫu thiết kế chuẩn (Pattern: URP Renderer2DData + Lit Material + Selective HDR Bloom)
- **Thiết lập tối thiểu để đèn 2D hoạt động:**
  1. Scene dùng URP `Renderer2DData` (không dùng 3D Universal Renderer hay Built-in).
  2. Mọi sprite/tilemap chịu ánh sáng dùng material **`Sprites-Lit-Default`** (hoặc Shader Graph `Sprite-Lit-Graph`). UI và bầu trời/glow core giữ `Sprites-Default` (Unlit).
  3. Đặt **1 `Global Light 2D`** (ví dụ `intensity = 0.35–0.6` ban đêm/hang động) phủ đủ các `Target Sorting Layers`.
- **Bóng đổ & Chiều sâu 3/4 Top-Down:** Gắn `ShadowCaster2D` với hình dáng nhỏ gọn ngay **dưới chân tường/cây** thay vì trùm toàn bộ mái; kết hợp Secondary Texture (`_NormalMap` / `_MaskTex`) để đèn đuốc tạo viền sáng rim nhẹ trên nhân vật và vách đá.
- **Shader Graph 17 & Post-Processing vừa phải cho Pixel/2D:** Dùng Shader Graph cho các hiệu ứng cốt lõi: `Hit Flash` (điều khiển qua `MaterialPropertyBlock`), `2D Outline` (4-neighbor alpha sample), `Dissolve` (Simple Noise + Step), và `Palette Swap` (texture LUT 1D lọc `Point`). Đặt `Bloom Threshold >= 1.1` để chỉ vật phát sáng HDR (lửa, ma pháp, mắt quái) mới tỏa sáng, không làm mờ UI/pixel thường.

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Toàn bộ sprite đen kịt hoặc phớt lờ đèn đuốc `Point Light 2D` | Gắn 3D Light thay vì `Light 2D`, thiếu `Global Light 2D` trên Sorting Layer, hoặc sprite dùng `Sprites-Default` (Unlit) | Dùng `Light 2D` + material `Sprites-Lit-Default` + kiểm tra `Target Sorting Layers` bao phủ đúng layer |
| Ánh sáng xuyên qua bức tường hoặc bóng đổ che mất mặt tiền tường | `ShadowCaster2D` chưa gán đúng Sorting Layers hoặc bao phủ toàn bộ hình chữ nhật tường | Bật `Self Shadows` hợp lý và đặt đa giác `ShadowCaster2D` ở phần chân tiếp xúc sàn |
| Bật Bloom làm cả nền cỏ/áo trắng của nhân vật phát sáng mờ mịt | Đặt `Bloom Threshold < 1.0` khi màu albedo bình thường chạm ngưỡng `1.0` | Đặt `Bloom Threshold >= 1.15`, chỉ dùng màu HDR (`Intensity > 1.2`) cho lõi đạn/lửa/phép |
| Dùng tài liệu `ScriptableRendererFeature` 2D cũ bị lỗi compile ở URP 17 (Unity 6) | URP 17 chuyển sang **Render Graph** (`RecordRenderGraph`) | Nếu viết custom pass ở Unity 6000.3, dùng Render Graph API mới (tra `lookup_unity_api` mục `RecordRenderGraph`) |

## Thông số khởi điểm & Kiểm chứng
- `Global Light 2D`: ban ngày `0.95–1.0`, hang động/đêm `0.35–0.50` với tint xanh lạnh (`#6E82B8`).
- **Tiêu chí test:** Đi vào hang tối cầm đuốc (`Point Light 2D`) thấy mặt tường được chiếu sáng đẹp, bóng đổ dừng sau lưng cột, và UI HUD không bị lóe Bloom.
