# ROM exceptions

Files that look like a ROM image or archive to `check_strict_rule.py` but are not a ROM. Each is listed with the owner's approval.

- `docs/upstream_issues/repro/godot_pipeline_cache.zip`: Godot bug reproduction project, no ROM data. approved by Vincent 2026-12-03
- `docs/upstream_issues/repro/godot_msdf_main_thread.zip`: Godot bug reproduction project, no ROM data. approved by Vincent 2026-12-03
- `docs/upstream_issues/repro/godot_glyph_cache.zip`: Godot bug reproduction project, no ROM data. approved by Vincent 2026-12-03
- `assets/mpf_package/media/rom_images_all.zip` (submodule): images decoded from the ROM, not a ROM image. approved by Vincent 2026-12-03

## Open point (Vincent, 2026-12-03)

For now the MPF game's DMD still uses images that come from captures; these are treated as exceptions. In the end the MPF code must be reworked
to use DMD images that come strictly from the CPU decode (frames drawn by the ROM's own code, replayed in Unicorn, `rom_data/dmd_code` in the asset repo).
