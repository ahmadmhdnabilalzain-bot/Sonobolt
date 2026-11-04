"""WCAG 2.2 contrast check for tokens.json. Writes contrast-results.md; exits 1 if a pair fails.

Standard library only: python tools/check_contrast.py
"""
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent

# (foreground, background, minimum, what the pair is for)
TEXT, LARGE, UI = 4.5, 3.0, 3.0
PAIRS = [
    ("text", "bg", TEXT, "Body text on the page"),
    ("text", "surface", TEXT, "Body text on a surface"),
    ("text", "surface-raised", TEXT, "Body text on a raised surface"),
    ("text-muted", "bg", TEXT, "Secondary text on the page"),
    ("text-muted", "surface", TEXT, "Secondary text on a surface"),
    ("text-muted", "surface-raised", TEXT, "Secondary text on a raised surface"),
    ("button-text", "button-bg", TEXT, "Primary button label"),
    ("button-text", "button-bg-hover", TEXT, "Primary button label, hover"),
    ("button-bg", "bg", UI, "Primary button against the page"),
    ("focus", "bg", UI, "Focus ring on the page"),
    ("focus", "surface", UI, "Focus ring on a surface"),
    ("line-strong", "bg", UI, "Input and control border on the page"),
    ("line-strong", "surface", UI, "Input and control border on a surface"),
    ("danger", "bg", TEXT, "Error text on the page"),
    ("danger", "surface", TEXT, "Error text on a surface"),
    ("danger", "danger-surface", TEXT, "Error text on its own tint"),
    ("on-danger", "danger", TEXT, "Label on a destructive button"),
    ("success", "bg", TEXT, "Success text on the page"),
    ("success", "surface", TEXT, "Success text on a surface"),
    ("success", "success-surface", TEXT, "Success text on its own tint"),
    ("on-success", "success", TEXT, "Label on a success fill"),
]
# Shown for information. WCAG exempts disabled controls and purely decorative lines.
EXEMPT = [
    ("text-disabled", "bg", "Disabled text"),
    ("line", "bg", "Decorative divider"),
]


def luminance(hex_colour):
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def main():
    assert abs(ratio("#FFFFFF", "#000000") - 21) < 1e-9 and abs(ratio("#777777", "#FFFFFF") - 4.48) < 0.01
    colours = json.loads((KIT / "tokens.json").read_text(encoding="utf-8"))["color"]
    lines = [
        "# Contrast results",
        "",
        "Written by `tools/check_contrast.py` from `tokens.json`, using the WCAG 2.2 relative luminance formula.",
        "The minimum is 4.5:1 for text and 3:1 for controls and focus rings. This tests colour pairs only,",
        "not real screens, and it does not model colour blindness.",
        "",
    ]
    failures = 0
    for theme, palette in colours.items():
        lines += [f"## {theme.capitalize()} theme", "", "| Result | Ratio | Minimum | Foreground | Background | Used for |", "|---|---|---|---|---|---|"]
        for fg, bg, minimum, use in PAIRS:
            r = ratio(palette[fg], palette[bg])
            ok = round(r, 4) >= minimum
            failures += not ok
            lines.append(f"| {'Pass' if ok else 'FAIL'} | {r:.2f}:1 | {minimum}:1 | `{fg}` {palette[fg]} | `{bg}` {palette[bg]} | {use} |")
        for fg, bg, use in EXEMPT:
            r = ratio(palette[fg], palette[bg])
            lines.append(f"| Exempt | {r:.2f}:1 | none | `{fg}` {palette[fg]} | `{bg}` {palette[bg]} | {use} |")
        lines.append("")
    lines.append(f"Failures: {failures}")
    (KIT / "contrast-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(line for line in lines if "FAIL" in line) or "All pairs pass")
    print(f"failures={failures} pairs={len(PAIRS) * len(colours)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
