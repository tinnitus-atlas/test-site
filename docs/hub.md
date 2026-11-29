# Hub: one site, one section per topic

The engine is shared; each topic (a "section") has its own settings file and records file. `hub.yaml` at the
repository root lists the sections.

- A section with `enabled: false` is listed but not built or run (for example a topic still being set up).
- With one enabled section, the site builds exactly as before (the single-topic site at the root).
- With two or more enabled sections, the same build command builds the hub: a front page listing the sections, and
  each section under its own address (for example `/tinnitus/`, `/visceral-fat/`). Shared files (styles, logo,
  scripts) stay at `/assets/`. `/hub/sections.json` lists the sections as data, and `/llms.txt` points AI tools to
  each section's own guide.
- The section named in `legacy_root` used to be the whole site. Its old addresses (for example `/treatments/...`)
  redirect permanently into its section, so existing links keep working.
- Each section's settings decide its record types, codes, sources, wording and evidence fields; nothing about a
  topic is written into the engine code.

Not yet per section (next steps): the nightly checks, drafting and extraction jobs still run for the main section
only; the launcher's first run will add a section and switch it on.
