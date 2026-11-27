# Krishi-Soft — working rules

- `README.md` is the architecture/design document. Before changing behaviour, read the relevant
  module section; after any design or code change, update README (module section, §8 decisions,
  §9 status table) in the same change.
- Append a dated entry to `DESIGN_HISTORY.md` for every design decision and every development
  step (what, why, files). Never rewrite past entries.
- Follow the modular rules in README §3: one package per module (`service.py` logic without
  tkinter, `page.py` = ttk.Frame UI), folder/file names only in `config.toml`, paths built only in `core/paths.py`,
  UID/year logic only via `core/`.
- `test-data/` is read-only reference input; generated data goes only under `artifacts/`.
- Read CSVs with `dtype=str, keep_default_na=False`; write `utf-8-sig`, atomically.
- Run `pytest` after changes; tests use a temporary config, never the real `artifacts/`.
