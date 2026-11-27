"""The maxio logo as inline SVG: "the rising m" (brand kit v2, see brand/kit/README.md).

Two arches of a lowercase m step upward like GPU load climbing from idle to
full, coloured cold (left) to hot (right). Same path and ramp as the website's
Wordmark component; keep them in sync.
"""

RISING_M_PATH = "M31 92 V68 A14.5 14.5 0 0 1 60 68 V92 M60 68 V46 A14.5 14.5 0 0 1 89 46 V92"
RAMP_DARK = (("0", "#7a2a8f"), (".38", "#e2445c"), (".7", "#f7801e"), ("1", "#ffd25a"))

LOCKUP_CSS = """
.mx-lockup { display: inline-flex; align-items: center; gap: .34em; line-height: 1; color: var(--mx-text);
  text-decoration: none; }
.mx-lockup svg { height: 1.06em; width: auto; display: block; }
.mx-lockup span { font-family: "Archivo", var(--mx-font); font-weight: 700; font-stretch: 112%;
  letter-spacing: -0.02em; text-transform: lowercase; }
"""


def mark_svg(gradient_id: str = "mx-rise", css_class: str = "") -> str:
    """The mark alone, cropped tight to the glyph. Each use on a page needs its own gradient_id."""
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in RAMP_DARK)
    cls = f' class="{css_class}"' if css_class else ""
    return (
        f'<svg{cls} viewBox="24.5 25 71 67" aria-hidden="true">'
        f'<defs><linearGradient id="{gradient_id}" x1="24" y1="92" x2="96" y2="25" gradientUnits="userSpaceOnUse">'
        f"{stops}</linearGradient></defs>"
        f'<path d="{RISING_M_PATH}" fill="none" stroke="url(#{gradient_id})" stroke-width="13"/></svg>'
    )


def lockup_html(gradient_id: str = "mx-rise-head", size: str = "22px") -> str:
    """Mark + 'maxio' in Archivo Bold at width 112%. Needs LOCKUP_CSS on the page."""
    return (
        f'<span class="mx-lockup" style="font-size:{size}" role="img" aria-label="maxio">'
        f"{mark_svg(gradient_id)}<span>maxio</span></span>"
    )
