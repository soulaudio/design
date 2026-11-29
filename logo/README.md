# Logo

The Soul Audio brand mark, a hand-drawn waveform emblem, same marker aesthetic as
the [Soul Audio Hand Drawn](../fonts/soul-audio-hand-drawn/) font. It sits beside
the wordmark in the Soul Player lockup.

## Assets

| file | format | use |
|------|--------|-----|
| [`svg/soulaudio-logo-black.svg`](svg/soulaudio-logo-black.svg) | vector | light backgrounds |
| [`svg/soulaudio-logo-white.svg`](svg/soulaudio-logo-white.svg) | vector | dark backgrounds |
| `png/soulaudio-logo-black.png` | raster (15778×14130, transparent) | light backgrounds |
| `png/soulaudio-logo-white.png` | raster (transparent) | dark backgrounds |
| `source/soulaudio-logo.af` | Affinity Designer | editable master |

Prefer the **SVG** everywhere it's supported, it's resolution-independent. The
PNGs are high-resolution exports on a transparent background for raster contexts.
`source/soulaudio-logo.af` is the editable source.

**Aspect ratio:** 15778 : 14130. On the web it can be tinted to follow the text
colour via a CSS mask (as the Soul Player site does with its `.mark`):

```css
.mark {
  aspect-ratio: 15778 / 14130;
  background: currentColor;
  -webkit-mask: url(soulaudio-logo-black.svg) center / contain no-repeat;
          mask: url(soulaudio-logo-black.svg) center / contain no-repeat;
}
```

## Clear space & don't

Keep clear space around the mark of at least the width of its lower stroke. Don't
recolour it (use the black or white variant), stretch it, or add effects.

## License

The Soul Audio logo is a **trademark** of datadir s.r.o. All rights reserved. It
is not covered by the repo's Apache license or the font's OFL. You may show the
unmodified mark to refer to Soul Audio; you may not modify it or use it as your
own brand. See [`../TRADEMARK.md`](../TRADEMARK.md).
