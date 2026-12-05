## Summary

<!-- Describe what changed and why. -->

## Verification Checklist

- [ ] `python3 scripts/release_preflight.py` passes
- [ ] `python3 scripts/generate_enterprise_sdks.py --check` passes (generated SDK artifacts were updated via the generator, not hand-edited)
- [ ] `python3 scripts/render_fern_changelog.py --check` passes
- [ ] `python3 scripts/build_example_fixtures.py --check` and `python3 scripts/validate_examples.py` pass
- [ ] `python3 -m pytest tests/ -v` passes
- [ ] Confirmed no real patient health information (PHI), live API keys, or private backend details appear in the diff
