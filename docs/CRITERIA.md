# Acceptance criteria · 数值验收判据

All thresholds below are **quantitative** and are enforced at generation time by the prompt template
(`agent_service/templates/plan_prompt.md`) — a threshold without a matching generation constraint is
how a pipeline keeps producing sub-par footage.

| Group | Key | Threshold | Provenance |
|---|---|---|---|
| audio | level_mean_db_min | raw mean ≥ −30 dB | measured in the author's production line (H3 I2V, 768×1344) |
| audio | speech_band_ratio_min | 300–3400 Hz ratio ≥ 10% | measured; weak event sounds measured 2.27%–6.99% |
| audio | peak_dbtp_max | ≤ −1 dBTP | measured; strong event sounds can hit −0.0 dBTP |
| audio | event_sound_writing_rule | concrete noun + action + tactile material | single-variable experiment: changing only the soundscape line moved the band ratio 2.27%→11.91% (124 frames) and 3.06%→13.99% (362 frames) |
| lipsync | metric | envelope correlation v4 (RMS envelope × mouth-activity envelope, Pearson) | two earlier threshold methods (dark-pixel ratio / Otsu) were disproved — do not revive them |
| lipsync | hard_floor | 0.41 | measured ceiling of the local open-source stack |
| lipsync | comparison_rule | horizontal comparison only | absolute r drifts with visual style and with the input |
| video | portrait | 768×1344 @ 24 fps | measured working tier |
| video | frames_rule | `n % 17 == 5`; 15 s tier = 362 frames | measured; generation time is super-linear in length (frames ×2.92 ⇒ exec ×6.12) — **never extrapolate linearly** |
| video | gpu_seconds_per_video_second | 71.93 (measured range 70.38–71.93) | measured, n=2 |
| delivery | duration_s | 10.000 s / 768×1360 / h264+aac / not silent / first frame anchored | measured |
| compliance | labels | AI-generated + fictional performance + marketing + a 5 s on-screen label | the label is added in the editor, **never inside the generated frames** |

## Why criteria live in the service

The service does not write the script — the calling agent does. The service keeps the **bar**
(density band, event-sound strength, spec numbers), so the same numbers apply no matter which model
or which agent is driving. That is what makes the output comparable across runs and buyers.
