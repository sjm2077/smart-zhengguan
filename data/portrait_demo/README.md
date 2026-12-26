# Portrait demo datasets

`student_portrait_demo.sql` defines the auditable D-grade demo records used to demonstrate student portrait and warning interactions.

- Dataset: `student_portrait_demo_v1`
- Updated: `2026-11-23`
- Scope: grade, major, class, masked individual, semester metrics, and risk events
- Restriction: visualization and interaction demonstration only

`teacher_score_2026_demo.json` defines the portal-owned 2026 teacher score dataset used by the teacher portrait page.

- Dataset: `teacher_score_2026_demo_v1`
- Updated: `2026-11-24`
- Scope: six teacher dimensions (teaching, papers, research, service, awards, education outcomes)
- Source: derived from the read-only `pspa-faculty-portrait` 2024 scores with a stable per-name factor
- Restriction: visualization and interaction demonstration only; not a formal appraisal basis

The portal must display the demo badge whenever these records are shown. Formal teaching or graduate-system exports should replace this dataset through a read-only adapter; the four independent subsystems are not modified by this dataset.
