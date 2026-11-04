# Contrast results

Written by `tools/check_contrast.py` from `tokens.json`, using the WCAG 2.2 relative luminance formula.
The minimum is 4.5:1 for text and 3:1 for controls and focus rings. This tests colour pairs only,
not real screens, and it does not model colour blindness.

## Dark theme

| Result | Ratio | Minimum | Foreground | Background | Used for |
|---|---|---|---|---|---|
| Pass | 17.86:1 | 4.5:1 | `text` #F4F4F2 | `bg` #0B0B0C | Body text on the page |
| Pass | 16.56:1 | 4.5:1 | `text` #F4F4F2 | `surface` #151517 | Body text on a surface |
| Pass | 14.93:1 | 4.5:1 | `text` #F4F4F2 | `surface-raised` #1F1F22 | Body text on a raised surface |
| Pass | 8.31:1 | 4.5:1 | `text-muted` #A8A8AD | `bg` #0B0B0C | Secondary text on the page |
| Pass | 7.70:1 | 4.5:1 | `text-muted` #A8A8AD | `surface` #151517 | Secondary text on a surface |
| Pass | 6.94:1 | 4.5:1 | `text-muted` #A8A8AD | `surface-raised` #1F1F22 | Secondary text on a raised surface |
| Pass | 17.86:1 | 4.5:1 | `button-text` #0B0B0C | `button-bg` #F4F4F2 | Primary button label |
| Pass | 13.51:1 | 4.5:1 | `button-text` #0B0B0C | `button-bg-hover` #D6D6D3 | Primary button label, hover |
| Pass | 17.86:1 | 3.0:1 | `button-bg` #F4F4F2 | `bg` #0B0B0C | Primary button against the page |
| Pass | 17.86:1 | 3.0:1 | `focus` #F4F4F2 | `bg` #0B0B0C | Focus ring on the page |
| Pass | 16.56:1 | 3.0:1 | `focus` #F4F4F2 | `surface` #151517 | Focus ring on a surface |
| Pass | 4.74:1 | 3.0:1 | `line-strong` #7C7C82 | `bg` #0B0B0C | Input and control border on the page |
| Pass | 4.40:1 | 3.0:1 | `line-strong` #7C7C82 | `surface` #151517 | Input and control border on a surface |
| Pass | 6.87:1 | 4.5:1 | `danger` #EE7468 | `bg` #0B0B0C | Error text on the page |
| Pass | 6.37:1 | 4.5:1 | `danger` #EE7468 | `surface` #151517 | Error text on a surface |
| Pass | 6.04:1 | 4.5:1 | `danger` #EE7468 | `danger-surface` #2A1513 | Error text on its own tint |
| Pass | 6.87:1 | 4.5:1 | `on-danger` #0B0B0C | `danger` #EE7468 | Label on a destructive button |
| Pass | 9.16:1 | 4.5:1 | `success` #86BD9C | `bg` #0B0B0C | Success text on the page |
| Pass | 8.49:1 | 4.5:1 | `success` #86BD9C | `surface` #151517 | Success text on a surface |
| Pass | 7.62:1 | 4.5:1 | `success` #86BD9C | `success-surface` #13231A | Success text on its own tint |
| Pass | 9.16:1 | 4.5:1 | `on-success` #0B0B0C | `success` #86BD9C | Label on a success fill |
| Exempt | 3.88:1 | none | `text-disabled` #6E6E74 | `bg` #0B0B0C | Disabled text |
| Exempt | 1.45:1 | none | `line` #2E2E32 | `bg` #0B0B0C | Decorative divider |

## Light theme

| Result | Ratio | Minimum | Foreground | Background | Used for |
|---|---|---|---|---|---|
| Pass | 17.86:1 | 4.5:1 | `text` #0B0B0C | `bg` #F4F4F2 | Body text on the page |
| Pass | 16.32:1 | 4.5:1 | `text` #0B0B0C | `surface` #EAEAE7 | Body text on a surface |
| Pass | 19.67:1 | 4.5:1 | `text` #0B0B0C | `surface-raised` #FFFFFF | Body text on a raised surface |
| Pass | 6.73:1 | 4.5:1 | `text-muted` #55555A | `bg` #F4F4F2 | Secondary text on the page |
| Pass | 6.15:1 | 4.5:1 | `text-muted` #55555A | `surface` #EAEAE7 | Secondary text on a surface |
| Pass | 7.41:1 | 4.5:1 | `text-muted` #55555A | `surface-raised` #FFFFFF | Secondary text on a raised surface |
| Pass | 17.86:1 | 4.5:1 | `button-text` #F4F4F2 | `button-bg` #0B0B0C | Primary button label |
| Pass | 12.28:1 | 4.5:1 | `button-text` #F4F4F2 | `button-bg-hover` #2E2E32 | Primary button label, hover |
| Pass | 17.86:1 | 3.0:1 | `button-bg` #0B0B0C | `bg` #F4F4F2 | Primary button against the page |
| Pass | 17.86:1 | 3.0:1 | `focus` #0B0B0C | `bg` #F4F4F2 | Focus ring on the page |
| Pass | 16.32:1 | 3.0:1 | `focus` #0B0B0C | `surface` #EAEAE7 | Focus ring on a surface |
| Pass | 4.05:1 | 3.0:1 | `line-strong` #77777C | `bg` #F4F4F2 | Input and control border on the page |
| Pass | 3.70:1 | 3.0:1 | `line-strong` #77777C | `surface` #EAEAE7 | Input and control border on a surface |
| Pass | 5.84:1 | 4.5:1 | `danger` #AE3126 | `bg` #F4F4F2 | Error text on the page |
| Pass | 5.33:1 | 4.5:1 | `danger` #AE3126 | `surface` #EAEAE7 | Error text on a surface |
| Pass | 5.20:1 | 4.5:1 | `danger` #AE3126 | `danger-surface` #F6E3E0 | Error text on its own tint |
| Pass | 6.43:1 | 4.5:1 | `on-danger` #FFFFFF | `danger` #AE3126 | Label on a destructive button |
| Pass | 5.89:1 | 4.5:1 | `success` #1C6B45 | `bg` #F4F4F2 | Success text on the page |
| Pass | 5.38:1 | 4.5:1 | `success` #1C6B45 | `surface` #EAEAE7 | Success text on a surface |
| Pass | 5.37:1 | 4.5:1 | `success` #1C6B45 | `success-surface` #DFEDE5 | Success text on its own tint |
| Pass | 6.48:1 | 4.5:1 | `on-success` #FFFFFF | `success` #1C6B45 | Label on a success fill |
| Exempt | 2.96:1 | none | `text-disabled` #8E8E92 | `bg` #F4F4F2 | Disabled text |
| Exempt | 1.35:1 | none | `line` #D4D4D0 | `bg` #F4F4F2 | Decorative divider |

Failures: 0
