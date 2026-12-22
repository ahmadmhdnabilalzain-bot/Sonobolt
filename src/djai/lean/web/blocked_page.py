"""The page a visitor from outside the allowed countries gets (``country_gate.py``). ``{{FONT}}`` is filled in there.

Here and not in ``static/``: that folder holds only the built site.
"""

TEMPLATE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<meta name="theme-color" content="#0B0B0C">
<title>Sonobolt · Available in the UAE only</title>
<link rel="icon" href="data:,">
<style>
@font-face{font-family:Host Grotesk;src:url(data:font/woff2;base64,{{FONT}}) format("woff2");font-weight:400 600}
:root{--ink:#0B0B0C;--paper:#F4F4F2;--mute:#9A9A98;--line:#232325;--m:20px;color-scheme:dark}
@media(min-width:900px){:root{--m:64px}}
*{box-sizing:border-box;margin:0;padding:0}
html{background:var(--ink);color:var(--paper);-webkit-text-size-adjust:100%;-webkit-font-smoothing:antialiased}
body{min-height:100vh;min-height:100svh;display:flex;flex-direction:column;padding:0 var(--m);font:400 17px/1.5 "Host Grotesk",system-ui,sans-serif}
header{height:64px;display:flex;align-items:center}
header svg{height:20px;width:auto}
main{flex:1;display:flex;flex-direction:column;justify-content:center;gap:40px;max-width:720px;padding:32px 0 96px}
h1{font-weight:500;font-size:clamp(2.25rem,10vw,4rem);line-height:1.06;letter-spacing:-.02em;text-wrap:balance}
p{color:var(--mute);margin-top:12px}
section+section{border-top:1px solid var(--line);padding-top:40px}
[lang=ar]{font-family:system-ui,"Segoe UI",Tahoma,sans-serif}
[lang=ar] h1{font-size:clamp(2rem,8.5vw,3.5rem);line-height:1.35;letter-spacing:0}
</style>
</head>
<body>
<header><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 462.9 76.4" role="img" aria-label="Sonobolt"><path fill="#F4F4F2" transform="translate(-9.55 0) scale(0.79583)" d="M60 0A48 48 0 0 0 12 48L36 44L60 46ZM36 96A48 48 0 0 0 84 48L60 52L36 50Z"/><path fill="#F4F4F2" d="M107.21 40.3L117.81 40.3L117.69 39.29C116.33 27.91 106.87 23.45 96.39 23.45C88.03 23.45 77.09 27.1 77.09 37.13C77.09 47.37 87.43 51.56 95.71 54.03C99.34 55.11 107.98 57.71 107.98 62.44C107.98 66.31 100.87 67.02 98.09 67.02C92.3 67.02 88.89 66.09 87.08 60.14L86.89 59.5L76.3 59.5L76.45 60.53C78.09 72.03 87.8 76.34 98.39 76.34C106.97 76.34 118.41 72.55 118.41 62.23C118.41 52.27 108.13 47.45 99.93 45.07C96.29 44.01 87.53 41.64 87.53 36.85C87.53 33.42 94.11 32.78 96.56 32.78C102.24 32.78 105.5 33.71 107.04 39.63ZM175.41 49.9C175.41 33.82 165.79 23.4 149.51 23.4C133.23 23.4 123.61 33.82 123.61 49.9C123.61 65.98 133.23 76.4 149.51 76.4C165.79 76.4 175.41 65.98 175.41 49.9ZM149.51 32.9C160.19 32.9 164.61 39.88 164.61 49.9C164.61 59.92 160.19 66.9 149.51 66.9C138.82 66.9 134.41 59.92 134.41 49.9C134.41 39.88 138.82 32.9 149.51 32.9ZM229.19 49.9C229.19 45.64 228.59 41.31 227.02 37.34C223.36 28.08 215.5 23.4 205.69 23.4C195.89 23.4 188.03 28.08 184.37 37.34C182.8 41.31 182.19 45.64 182.19 49.9L182.19 75.8L192.99 75.8L192.99 49.9C192.99 41.38 195.75 32.9 205.69 32.9C215.64 32.9 218.39 41.38 218.39 49.9L218.39 75.8L229.19 75.8ZM287.78 49.9C287.78 33.82 278.16 23.4 261.88 23.4C245.59 23.4 235.98 33.82 235.98 49.9C235.98 65.98 245.59 76.4 261.88 76.4C278.16 76.4 287.78 65.98 287.78 49.9ZM261.88 32.9C272.56 32.9 276.98 39.88 276.98 49.9C276.98 59.92 272.56 66.9 261.88 66.9C251.19 66.9 246.78 59.92 246.78 49.9C246.78 39.88 251.19 32.9 261.88 32.9ZM346.32 49.9C346.32 33.82 336.7 23.4 320.42 23.4C315.11 23.4 309.8 24.53 305.32 27.39L305.32 0L294.52 0L294.52 49.9C294.52 65.98 304.14 76.4 320.42 76.4C336.7 76.4 346.32 65.98 346.32 49.9ZM320.42 32.9C331.1 32.9 335.52 39.88 335.52 49.9C335.52 59.92 331.1 66.9 320.42 66.9C309.74 66.9 305.32 59.92 305.32 49.9C305.32 39.88 309.74 32.9 320.42 32.9ZM403.32 49.9C403.32 33.82 393.7 23.4 377.42 23.4C361.14 23.4 351.52 33.82 351.52 49.9C351.52 65.98 361.14 76.4 377.42 76.4C393.7 76.4 403.32 65.98 403.32 49.9ZM377.42 32.9C388.1 32.9 392.52 39.88 392.52 49.9C392.52 59.92 388.1 66.9 377.42 66.9C366.74 66.9 362.32 59.92 362.32 49.9C362.32 39.88 366.74 32.9 377.42 32.9ZM409.31 0L419.84 0L419.84 75.8L409.31 75.8ZM433.44 75.8L443.97 75.8L443.97 33.5L462.9 33.5L462.9 24L454.5 24L454.5 0L443.97 0L443.97 24L425.04 24L425.04 33.5L433.44 33.5Z"/></svg></header>
<main>
<section>
<h1>Available in the UAE only</h1>
<p>Sonobolt is offered to visitors in the United Arab Emirates.</p>
</section>
<section lang="ar" dir="rtl">
<h1>متاح في الإمارات فقط</h1>
<p>خدمة Sonobolt متاحة للزوار في دولة الإمارات العربية المتحدة.</p>
</section>
</main>
</body>
</html>
'''
