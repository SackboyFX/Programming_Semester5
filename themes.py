"""Colour/font themes for the PsetCheck app (Streamlit.py).

Pick one in Streamlit.py with THEME = "...". Each theme is just a dict of colours and fonts;
theme_css() turns it into the CSS that styles the page.
"""

THEMES = {
    # Acid lime on near-black, blue accents, condensed display type, monospace labels, corner brackets
    "tactical": {
        "dark": True,
        "bg": "#0E0F11", "surface": "#16181B", "border": "#2B2E33",
        "ink": "#E9EBE6", "muted": "#8A9097",
        "accent": "#C6F24A", "on_accent": "#0E0F11",       # buttons
        "accent2": "#4B44F2",                                # step numbers, details
        "pass": "#C6F24A", "fail": "#FF5B3A",
        "header_bg": "#C6F24A", "header_fg": "#0E0F11", "header_muted": "#3D4A12",
        "font_display": "'Big Shoulders Display', sans-serif",
        "font_body": "'Inter', sans-serif",
        "font_label": "'JetBrains Mono', monospace",
        "fonts": "Big+Shoulders+Display:wght@700;800&family=Inter:wght@400;600&family=JetBrains+Mono:wght@500;700",
        "radius": "2px", "border_width": "1px", "upper": True, "brackets": True,
        "kpi_bar": None, "pattern": None,
    },

    # 60s print: green field, magenta-red and cyan dots, bold grotesk in white
    "cybernetic": {
        "dark": True,
        "bg": "#2E9C52", "surface": "#278746", "border": "#2E9C52",
        "ink": "#FFFFFF", "muted": "#CDEBD6",
        "accent": "#F2385A", "on_accent": "#FFFFFF",
        "accent2": "#22A8E0",
        "pass": "#22A8E0", "fail": "#F2385A",
        "header_bg": "#2E9C52", "header_fg": "#FFFFFF", "header_muted": "#CDEBD6",
        "font_display": "'Inter Tight', sans-serif",
        "font_body": "'Inter Tight', sans-serif",
        "font_label": "'Inter Tight', sans-serif",
        "fonts": "Inter+Tight:wght@400;600;800",
        "radius": "14px", "border_width": "0px", "upper": False, "brackets": False,
        "kpi_bar": None,
        # rows of red rings with cyan dots under the header
        "pattern": "radial-gradient(circle at center, #22A8E0 0 5px, #F2385A 5px 11px, transparent 11px) 0 0 / 26px 26px",
    },

    # Riso poster: paper white, mint fills, chocolate-brown outlines, quirky serif
    "riso": {
        "dark": False,
        "bg": "#F3F0E8", "surface": "#FBFAF6", "border": "#5A2A1E",
        "ink": "#4A2117", "muted": "#8B6A5E",
        "accent": "#A8E6DC", "on_accent": "#4A2117",
        "accent2": "#5A2A1E",
        "pass": "#2F8F80", "fail": "#B23A2A",
        "header_bg": "#F3F0E8", "header_fg": "#4A2117", "header_muted": "#8B6A5E",
        "font_display": "'Fraunces', serif",
        "font_body": "'Inter', sans-serif",
        "font_label": "'Inter', sans-serif",
        "fonts": "Fraunces:opsz,wght,SOFT@9..144,600,100&family=Inter:wght@400;600",
        "radius": "22px", "border_width": "2px", "upper": False, "brackets": False,
        "kpi_bar": None, "pattern": None,
    },

    # Black-and-white photo feel with flat pastel shapes, thin lowercase type
    "pastel-noir": {
        "dark": True,
        "bg": "#0B0B0C", "surface": "#151517", "border": "#26262A",
        "ink": "#F2F2F2", "muted": "#8C8C90",
        "accent": "#FF8AD8", "on_accent": "#0B0B0C",
        "accent2": "#F7D04B",
        "pass": "#7CC4F8", "fail": "#FF8AD8",
        "header_bg": "#0B0B0C", "header_fg": "#FF8AD8", "header_muted": "#F7D04B",
        "font_display": "'Inter', sans-serif",
        "font_body": "'Inter', sans-serif",
        "font_label": "'Inter', sans-serif",
        "fonts": "Inter:wght@300;400;600",
        "radius": "18px", "border_width": "1px", "upper": False, "brackets": False, "lower_titles": True,
        "kpi_bar": None, "pattern": None,
    },

    # Y2K CD: hot pink, black, holographic gradient, heavy tight grotesk
    "holo": {
        "dark": True,
        "bg": "#060606", "surface": "#121212", "border": "#242424",
        "ink": "#FFFFFF", "muted": "#9A9A9A",
        "accent": "#FF1F8E", "on_accent": "#FFFFFF",
        "accent2": "#FF1F8E",
        "pass": "#3CE6B0", "fail": "#FF1F8E",
        "header_bg": "#FF1F8E", "header_fg": "#FFFFFF", "header_muted": "#FFD1E8",
        "font_display": "'Inter', sans-serif",
        "font_body": "'Inter', sans-serif",
        "font_label": "'Inter', sans-serif",
        "fonts": "Inter:wght@400;600;900",
        "radius": "10px", "border_width": "1px", "upper": False, "brackets": False,
        "kpi_bar": "linear-gradient(90deg, #ffd6f0, #c9f7ff, #fff6b8, #d7c9ff, #ffd6f0)",
        "pattern": None,
    },
}


def theme_css(t):
    """All page styling for theme t, as one <style> block (+ the Google Fonts link)."""
    upper = "text-transform: uppercase; letter-spacing: .08em;" if t["upper"] else ""
    title_case = "text-transform: lowercase;" if t.get("lower_titles") else ""
    title_weight = 300 if t.get("lower_titles") else 800
    brackets = f"""
        .pc-card {{ position: relative; overflow: visible; }}
        .pc-card::before, .pc-card::after {{ content: ""; position: absolute; width: 14px; height: 14px; pointer-events: none; }}
        .pc-card::before {{ top: -1px; left: -1px; border-top: 2px solid {t['accent']}; border-left: 2px solid {t['accent']}; }}
        .pc-card::after {{ bottom: -1px; right: -1px; border-bottom: 2px solid {t['accent']}; border-right: 2px solid {t['accent']}; }}
    """ if t["brackets"] else ""
    pattern = f".pc-pattern {{ height: 26px; background: {t['pattern']}; margin: 0 -24px; }}" if t["pattern"] else ".pc-pattern { display: none; }"

    return f"""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family={t['fonts']}&display=swap" rel="stylesheet">
    <style>
        body {{ background: {t['bg']} !important; color: {t['ink']}; font-family: {t['font_body']}; }}
        .pc-display {{ font-family: {t['font_display']}; font-weight: {title_weight}; color: {t['ink']}; {title_case} line-height: 1.05; }}
        .pc-label {{ font-family: {t['font_label']}; font-weight: 700; color: {t['accent2']}; {upper} }}
        .pc-muted {{ color: {t['muted']}; font-family: {t['font_body']}; }}
        .pc-card {{ background: {t['surface']} !important; border: {t['border_width']} solid {t['border']} !important;
                    border-radius: {t['radius']} !important; box-shadow: none !important; color: {t['ink']}; }}
        .q-btn {{ border-radius: {t['radius']} !important; font-family: {t['font_label']}; font-weight: 700; {upper} }}
        .pc-btn {{ background: {t['accent']} !important; {'border: 2px solid ' + t['border'] + ';' if not t['dark'] else ''} }}
        .pc-btn, .pc-btn .q-btn__content, .pc-btn .q-icon {{ color: {t['on_accent']} !important; }}
        .q-table__container, .q-table {{ background: transparent !important; color: {t['ink']} !important; }}
        .q-table th {{ color: {t['muted']} !important; font-family: {t['font_label']}; font-weight: 700; {upper} font-size: 11px; }}
        .q-table td {{ font-family: {t['font_body']}; }}
        .q-table thead tr, .q-table tbody td {{ border-color: {t['border']} !important; }}
        .q-uploader {{ background: {t['surface']} !important; border-radius: {t['radius']} !important; color: {t['ink']}; box-shadow: none; border: {t['border_width']} solid {t['border']}; }}
        .q-uploader__header {{ background: {t['accent']} !important; color: {t['on_accent']} !important; }}
        .q-uploader__list {{ background: transparent !important; }}
        .q-field__control, .q-menu {{ background: {t['surface']} !important; color: {t['ink']} !important; }}
        .pc-header {{ background: {t['header_bg']} !important; color: {t['header_fg']}; }}
        .pc-kpi-bar {{ height: 6px; align-self: stretch; margin: -16px -16px 8px -16px;
                       border-radius: {t['radius']} {t['radius']} 0 0; }}
        {pattern}
        {brackets}
    </style>
    """
