---
doc_id: pb_object_pooling_and_zero_gc
title: "Object Pooling & Zero-GC Hot-Path Patterns (Unity 6000.3)"
domain: foundation
subtopics: [object_pool, zero_gc, contact_filter_2d, material_property_block, string_to_hash]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_14_performance_profiling_memory_builds_and_testing]
sources:
  - "Unity 6000.3 Scripting API: UnityEngine.Pool.ObjectPool<T>, Physics2D.OverlapCircle(ContactFilter2D)"
  - "UnityLessonDocs: 14_performance_profiling_memory_builds_and_testing.md"
starting_numbers:
  projectile_pool_default_cap: 32
  projectile_pool_max_size: 256
  hit_buffer_capacity: 16
  target_gc_alloc_per_frame_bytes: 0
---

## Bài toán & Bối cảnh
Game top-down bullet-hell/roguelite bắn hàng trăm viên đạn, số sát thương bay (`damage numbers`), hạt VFX và gọi `OverlapCircle` liên tục mỗi frame. Nếu dùng `Instantiate/Destroy`, nối chuỗi `string`, hay `OverlapCircleAll`, GC spike sẽ làm game khựng định kỳ mỗi 1–2 giây.

## Mẫu thiết kế chuẩn (Pattern: Thin MonoBehaviour + ScriptableObject + Plain C#)
- **Built-in `UnityEngine.Pool.ObjectPool<T>`:** Dùng trực tiếp API chuẩn của Unity 6 (`collectionCheck: true` khi debug để bắt double-release). Mọi đạn/VFX/AudioSource tái sử dụng phải reset toàn bộ state (`linearVelocity = Vector2.zero`, `TrailRenderer.Clear()`, reset color/scale) trong `actionOnRelease` / `OnDisable()`, và set `transform.SetPositionAndRotation` **TRƯỚC** khi `gameObject.SetActive(true)`.
- **Zero-GC Physics2D Queries:** Khai báo sẵn `private readonly List<Collider2D> _hitBuffer = new(16);` và `ContactFilter2D`, gọi `Physics2D.OverlapCircle(pos, radius, _filter, _hitBuffer)` thay cho `*All` hoặc `*NonAlloc` cũ.
- **Zero-GC Visuals & Text:** Cache `Animator.StringToHash(...)` và `Shader.PropertyToID(...)` ở `static readonly`; đổi flash trắng bằng `MaterialPropertyBlock` thay vì sửa `spriteRenderer.material`; cập nhật TMP bằng `tmp.SetText("{0}/{1}", hp, maxHp)` thay cho string interpolation `$"{hp}/{maxHp}"`.

```csharp
// Unity 6000.3 Zero-GC Overlap + ObjectPool pattern
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class ZeroGcAreaScanner
{
    private readonly List<Collider2D> _results = new(16);
    private ContactFilter2D _filter;

    public ZeroGcAreaScanner(LayerMask targetLayers)
    {
        _filter = new ContactFilter2D { useTriggers = true };
        _filter.SetLayerMask(targetLayers);
        _filter.useLayerMask = true;
    }

    public List<Collider2D> ScanCircle(Vector2 center, float radius)
    {
        _results.Clear();
        Physics2D.OverlapCircle(center, radius, _filter, _results);
        return _results;
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Đạn tái sử dụng từ pool kéo vệt trail dài ngang màn hình | Quên xóa lịch sử điểm của `TrailRenderer` hoặc set vị trí sau khi bật `SetActive(true)` | Set `transform.position` trước khi `SetActive(true)`, gọi `trail.Clear()` và reset `rb.linearVelocity = Vector2.zero` khi release |
| Crash hoặc lỗi double-release khi hai projectile va cùng 1 frame | Gọi `pool.Release(this)` hai lần trong cùng frame va chạm | Giữ cờ `private bool _released;` trên pooled item và bật `collectionCheck: true` lúc phát triển |
| Sửa flash trắng cho quái làm vỡ SRP Batcher và leak 50 Material | Gọi `spriteRenderer.material.SetFloat(...)` tạo instance material mới cho từng quái | Dùng chung 1 Material và cập nhật từng quái qua `MaterialPropertyBlock` |
| Profiler báo `GC.Alloc` hàng chục KB mỗi giây | Dùng `Physics2D.OverlapCircleAll`, `TMP_Text.text = $"{a}"`, hoặc truyền chuỗi vào `Animator.SetFloat("MoveX", x)` | Chuyển sang `ContactFilter2D + List<Collider2D>`, `tmp.SetText(...)`, và `Animator.StringToHash` |

## Thông số khởi điểm & Kiểm chứng
- Khởi tạo trước (`prewarm`) pool đạn/số sát thương ngay tại màn loading hoặc `Start()`.
- **Tiêu chí test:** Bật Unity Profiler (Deep Profile tắt, Allocation Call Stack bật) trong combat 30s — cột `GC.Alloc` tại `Update`/`FixedUpdate` gameplay phải đạt **0 B/frame**.
