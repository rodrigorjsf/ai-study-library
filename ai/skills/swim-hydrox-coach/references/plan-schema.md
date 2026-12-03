# Plan schema (`plan.json`)

The coach writes `plan.json`; `scripts/check_plan.py` checks it mechanically; the validator grades it; `scripts/render_pdf.py` turns it into the PDF. Every athlete-facing string is in the athlete's language (`language`); keys stay English.

```json
{
  "schema_version": 2,
  "language": "pt-BR",
  "title": "Plano de força e condicionamento — Natação 100/200 m + HYDROX",
  "athlete_summary": "30 anos · ex-competidor · 100 m livre e 200 m medley · histórico de dor no joelho, liberado",
  "goal": "Baixar o 100 m livre de 1:05 para 1:02 e completar o HYDROX abaixo de 60 min",
  "start_date": "2027-01-04",
  "weeks_total": 12,
  "how_to_use": ["short instruction", "..."],
  "intensity_scale": [{"label": "RPE 7 / RIR 3", "meaning": "..."}],
  "red_flags": ["stop and seek a professional when ..."],
  "schedule": [
    {"day": "Seg", "slots": [{"time": "AM", "kind": "swim", "label": "Natação técnica"},
                             {"time": "PM", "kind": "dryland", "label": "Sessão A"}]}
  ],
  "phases": [
    {"id": "P1", "name": "Base", "weeks": [1, 4], "focus": "...", "rule_ids": ["PER-1", "LD-2"]}
  ],
  "sessions": {
    "A": {"name": "Força superior + core", "modality": "gym", "duration_min": 55,
          "warmup": ["8 min de remo leve e mobilidade"], "cooldown": ["3 min de alongamento"]}
  },
  "microcycles": [
    {
      "weeks": [1, 2],
      "phase": "P1",
      "deload": false,
      "focus": "...",
      "rule_ids": ["PRG-1"],
      "sessions": [
        {
          "session": "A",
          "day": "Seg",
          "blocks": [
            {
              "name": "Bloco principal",
              "format": "straight",
              "rounds": null,
              "minutes": 18,
              "exercises": [
                {"name": "Remada curvada com barra", "sets": 3, "reps": "8",
                 "intensity": "RPE 7 (RIR 3)", "rest_s": 90,
                 "tempo": null, "notes": null, "rule_ids": ["STR-2"]}
              ]
            }
          ]
        }
      ]
    }
  ],
  "tests": [
    {"name": "Teste de 1RM estimado (Epley)", "weeks": [1, 6, 12], "protocol": "...", "metric": "kg"}
  ],
  "substitutions": [
    {"if": "dor no joelho > 3/10", "replace": "Afundo", "with": "Step-up baixo", "why": "..."}
  ],
  "references": ["S60 Bosquet L, et al. Effects of tapering on performance: a meta-analysis. ..."]
}
```

## Field rules

- `weeks_total` ≥ 12. `microcycles[].weeks` is an inclusive `[first, last]` range; the ranges cover 1..`weeks_total` with no gap and no overlap. A microcycle spans 1 or 2 weeks; a 2-week microcycle means "repeat the same prescription both weeks".
- `format` is one of `straight`, `superset`, `circuit`, `emom`, `amrap`, `intervals`. `rounds` is an integer for `circuit`, `emom`, `amrap`, `intervals`, else `null`.
- `minutes` is an integer ≥ 1 on every block: its planned duration, counting work, rest and changeovers. It may not be lower than the work and rest it prescribes (≈ 20 s of work per set plus `rest_s`).
- Warm-up and cool-down lines state their minutes as `N min`. For every microcycle session, warm-up minutes + block `minutes` + cool-down minutes ≤ the session's `duration_min`.
- A load written in kg leads the `intensity` string (`"65 kg (≈80% do 1RM est.)"`): the first kg value is read as the prescribed load. Between consecutive non-deload microcycles the same exercise of the same session rises at most 10% or one 2.5 kg step, unless a test week falls between them (LOAD-4).
- When the profile records a knee history, every knee-loading exercise (squat, lunge, leg press, step-up, thruster, burpee, jump, sled, rowing erg, knee extension) has a knee note in `notes` or cites `INJ-1`.
- `tests[].weeks` includes week 1 and stays within 1..`weeks_total`.
- `sets` is an integer ≥ 1. `reps` is a non-empty string: `"8"`, `"6-8"`, `"30 s"`, `"250 m"`, `"máx. técnico"`. `intensity` is a non-empty string naming RPE/RIR, %1RM, a load, a pace or a heart-rate zone. `rest_s` is an integer ≥ 0.
- `modality` is one of `gym`, `calisthenics`, `circuit`, `mixed`. `kind` in `schedule` is one of `swim`, `dryland`, `hydrox`, `crossfit`, `other`, `rest`.
- `rule_ids` name rules from `programming-rules.md`. Every phase and every microcycle cites at least one; an exercise cites one when a rule specifically drove it (a substitution, a contraindication, a progression).
- `deload: true` marks a deload microcycle.
- `references` lists only sources from the **Sources** list of `evidence.md`, each copied as its whole line, ID first (`"S60 Bosquet L, et al. Effects of tapering ..."`). `check_plan.py` rejects an entry whose first word is not a known source ID.
