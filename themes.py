"""Colour/font themes for the PsetCheck app (Streamlit.py).

Pick one in Streamlit.py with THEME = "...". Each theme is just a dict of colours and fonts;
theme_css() turns it into the CSS that styles the page.

Colour rule in "noir": pink ONLY for things you can click (buttons, the upload +, the rule picker).
Everything else is white or grey. Sky blue / yellow are reserved for results.
"""

THEMES = {
    # Refined pastel-noir: pink = clickable, the rest white/grey, results in sky blue / yellow
    "noir": {
        "dark": True,
        "bg": "#0B0B0C", "surface": "#151517", "border": "#26262A",
        "ink": "#F2F2F2", "muted": "#8C8C90",
        "accent": "#FF8AD8", "on_accent": "#0B0B0C",       # clickable things
        "accent2": "#6E6E74",                                # step numbers (01, 02 ...)
        "pass": "#7CC4F8", "fail": "#F7D04B", "rules_colour": "#F2F2F2",
        "badge_bg": "#26262A", "badge_fg": "#CFCFD2",        # the IFC / XLSX tags
        "uploader_header_bg": "#1E1E21", "uploader_header_fg": "#CFCFD2",
        "header_bg": "#0B0B0C", "header_fg": "#F2F2F2", "header_muted": "#8C8C90",
        "font_display": "'Inter', sans-serif",
        "font_body": "'Inter', sans-serif",
        "font_label": "'Inter', sans-serif",
        "fonts": "Inter:wght@300;400;600",
        "radius": "18px", "border_width": "1px", "upper": False, "lower_titles": True,
        "kpi_bar": None,
    },

    # First version: pink everywhere, yellow details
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
        "radius": "18px", "border_width": "1px", "upper": False, "lower_titles": True,
        "kpi_bar": None,
    },
}


def theme_css(t):
    """All page styling for theme t, as one <style> block (+ the Google Fonts link)."""
    upper = "text-transform: uppercase; letter-spacing: .08em;" if t["upper"] else ""
    title_case = "text-transform: lowercase;" if t.get("lower_titles") else ""
    title_weight = 300 if t.get("lower_titles") else 800
    up_bg = t.get("uploader_header_bg", t["accent"])      # pastel-noir: the whole upload bar in the accent colour
    up_fg = t.get("uploader_header_fg", t["on_accent"])

    return f"""
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family={t['fonts']}&display=swap" rel="stylesheet">
    <style>
        body {{ background: {t['bg']} !important; color: {t['ink']}; font-family: {t['font_body']}; }}
        .pc-display {{ font-family: {t['font_display']}; font-weight: {title_weight}; color: {t['ink']}; {title_case} line-height: 1.05; }}
        .pc-label {{ font-family: {t['font_label']}; font-weight: 600; color: {t['accent2']}; {upper} }}
        .pc-muted {{ color: {t['muted']}; font-family: {t['font_body']}; }}
        .pc-card {{ background: {t['surface']} !important; border: {t['border_width']} solid {t['border']} !important;
                    border-radius: {t['radius']} !important; box-shadow: none !important; color: {t['ink']}; }}

        /* clickable: buttons in the accent colour */
        .q-btn {{ border-radius: {t['radius']} !important; font-family: {t['font_label']}; font-weight: 600; {upper} }}
        .pc-btn {{ background: {t['accent']} !important; }}
        .pc-btn, .pc-btn .q-btn__content, .pc-btn .q-icon {{ color: {t['on_accent']} !important; }}

        /* tables */
        .q-table__container, .q-table {{ background: transparent !important; color: {t['ink']} !important; }}
        .q-table th {{ color: {t['muted']} !important; font-family: {t['font_label']}; font-weight: 600; {upper} font-size: 11px; }}
        .q-table td {{ font-family: {t['font_body']}; }}
        .q-table thead tr, .q-table tbody td {{ border-color: {t['border']} !important; }}

        /* upload boxes: bar in the header colour, the + button in the clickable colour */
        .q-uploader {{ background: {t['surface']} !important; border-radius: {t['radius']} !important; color: {t['ink']};
                       box-shadow: none; border: {t['border_width']} solid {t['border']}; }}
        .q-uploader__header {{ background: {up_bg} !important; color: {up_fg} !important; }}
        .q-uploader__header .q-btn {{ background: {t['accent']} !important; border-radius: 10px !important; }}
        .q-uploader__header .q-btn .q-icon {{ color: {t['on_accent']} !important; }}
        .q-uploader__list {{ background: transparent !important; }}

        /* rule picker */
        .q-field__control, .q-menu {{ background: {t['surface']} !important; color: {t['ink']} !important; }}

        .pc-header {{ background: {t['header_bg']} !important; color: {t['header_fg']}; }}
        .pc-kpi-bar {{ height: 6px; align-self: stretch; margin: -16px -16px 8px -16px;
                       border-radius: {t['radius']} {t['radius']} 0 0; }}
        .pc-pattern {{ display: none; }}
    </style>
    """
