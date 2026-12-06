---
doc_id: pb_audio_mixer_pooling_adaptive_music
title: "AudioMixer dB Math, Throttled SFX Pool & Adaptive Music (Unity 6000.3)"
domain: rendering_vfx_audio
subtopics: [audio_mixer, audio_source, adaptive_music, ducking, object_pool, fmod]
engine_scope: unity
unity_version: "6000.3"
render_pipeline: URP
scale_context: solo_indie
trust_tier: 1
evidence_ids: [cur_ul_13_audio_mixer_scene_transitions_and_input_rebinding, cur_gbr_21_art_audio_animation_deep]
sources:
  - "Unity 6000.3 Manual: AudioMixer, AudioSource; UnityLessonDocs 13; GameBuildRAG Synthesis 21"
starting_numbers:
  sfx_pool_size: 20
  sfx_same_cue_cooldown_sec: 0.045
  pitch_variance_min: 0.92
  pitch_variance_max: 1.08
  music_combat_hysteresis_exit_sec: 4.0
---

## Bài toán & Bối cảnh
Gọi `AudioSource.PlayClipAtPoint` khi nhặt 15 đồng xu hoặc 20 viên đạn nổ cùng lúc gây rè loa (*clipping*) và rác bộ nhớ; thanh trượt Volume gắn thẳng vào `AudioMixer` nghe ở mức `0.5` vẫn to gần bằng `1.0`; còn nhạc nền chuyển giữa Khám phá ↔ Chiến đấu bị nhảy cóc liên tục ở ranh giới aggro.

## Mẫu thiết kế chuẩn (Pattern: AudioCueSO + Pooled AudioManager + Logarithmic Mixer)
- **Thanh trượt Volume theo thang Logarit:** `AudioMixer.SetFloat("MasterVol", Mathf.Log10(Mathf.Clamp(sliderVal, 0.0001f, 1f)) * 20f)` để `[0.0001..1.0]` ánh xạ mượt sang `[-80..0 dB]`.
- **Pooled SFX + Cooldown Throttling (`AudioCueSO`):** Mỗi âm thanh khai báo trong `AudioCueSO` (`AudioClip[] variants`, `volume`, `pitchMin..pitchMax`, `minInterval = 0.045s`, `mixerGroup`). `AudioService` dùng `ObjectPool<AudioSource>` cố định `16–24` nguồn; nếu cùng một cue vừa phát trong `< minInterval` thì bỏ qua (hoặc thay giọng cũ nhất).
- **Adaptive Music có Hysteresis & Crossfade:** Chuyển state `Explore` → `Combat` ngay khi vào giao tranh, nhưng chỉ rút về `Explore` sau khi hết nguy hiểm liên tục `4.0s` (`exitHysteresis`) bằng `AudioMixerSnapshot.TransitionTo(fadeSec)` hoặc 2 `AudioSource` crossfade.
- **Voice Limiting & Import Settings:** SFX ngắn (`Decompress On Load`, `PCM`/`ADPCM`), nhạc nền dài (`Streaming`, `Vorbis`). Nếu dự án cần audio tương tác phức tạp theo tham số thời gian thực, cân nhắc **FMOD** hoặc **Wwise**.

```csharp
// Logarithmic AudioMixer volume conversion (Unity 6000.3)
using UnityEngine;
using UnityEngine.Audio;

public static class AudioMixerUtility
{
    public static void SetNormalizedVolume(AudioMixer mixer, string exposedParam, float linear01)
    {
        float clamped = Mathf.Clamp(linear01, 0.0001f, 1f);
        mixer.SetFloat(exposedParam, Mathf.Log10(clamped) * 20f);
    }
}
```

## Cạm bẫy của người đi trước (Pitfalls & Anti-patterns)
| Triệu chứng | Nguyên nhân gốc | Cách sửa chuẩn |
| :--- | :--- | :--- |
| Nhặt 15 đồng xu một lúc làm âm thanh nổ to chói tai (clipping) | Gọi `PlayClipAtPoint` không giới hạn số giọng và không có cooldown giữa các lần phát cùng âm thanh | Dùng pool `AudioSource` giới hạn và `minInterval` (`~0.045s`) cho mỗi `AudioCueSO` kèm random pitch `0.92–1.08` |
| Kéo thanh volume xuống 50% mà âm thanh hầu như không nhỏ đi | Truyền thẳng giá trị tuyến tính `[0..1]` vào `AudioMixer.SetFloat` (vốn dùng đơn vị decibel) | Quy đổi bằng `Mathf.Log10(Mathf.Clamp(v, 0.0001f, 1f)) * 20f` |
| Nạp toàn bộ file nhạc dài vào RAM làm tốn hàng trăm MB bộ nhớ | Để `Load Type = Decompress On Load` cho file nhạc nền BGM dài 3–5 phút | Đặt nhạc nền ở chế độ `Load Type = Streaming`, `Compression = Vorbis` |

## Thông số khởi điểm & Kiểm chứng
- Chia 4 Mixer Groups: `Master` -> `Music`, `SFX`, `UI`, `Ambience` (tùy chọn ducking `SFX` khi hội thoại/UI quan trọng bật lên).
- **Tiêu chí test:** Bắn 20 viên đạn/s liên tục âm thanh không bị vỡ tiếng; kéo slider volume xuống `0.5` nghe giảm một nửa rõ rệt và về `0` tắt hẳn tiếng.
