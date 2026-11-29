# SoulAudio Design

Design assets for SoulAudio — type, and whatever comes next.

## Contents

- **[`logo/`](logo/)** — the SoulAudio brand mark (SVG + PNG + Affinity source).
- **[`fonts/`](fonts/)** — type.
  - **[`soul-audio-hand-drawn/`](fonts/soul-audio-hand-drawn/)** — the hand-drawn
    marker display face used in the Soul Player wordmark. Ships OTF, TTF, WOFF2,
    and WOFF plus a ready-to-use web kit.
  - **[`tools/`](fonts/tools/)** — the Python build pipeline (SVG → fonts) and the
    spacing test/visualize/tune tooling.

## Build

```bash
cd fonts/tools
pip install -r requirements.txt
./build.sh
```

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the build/test workflow and
conventions.
