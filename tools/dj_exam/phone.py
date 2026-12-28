"""The same form as one page for a phone: no network, no key in the page. The last screen gives a line to send back."""
from __future__ import annotations

import html
import json

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DJ exam {form}</title><style>
body{{font:17px/1.45 system-ui,sans-serif;margin:0 auto;max-width:34em;padding:16px}}
fieldset{{border:0;border-top:1px solid #8886;margin:0;padding:14px 0}}label{{display:block;padding:9px 0}}
button{{font:inherit;padding:12px 18px}}textarea{{width:100%;height:7em}}</style>
<h1>DJ exam, form {form}</h1>
<p>{count} questions, about {minutes} minutes. Reading only. No looking anything up, no help. One sitting.
Answer every question; guess if you must.</p>
<form id="f">{body}<button type="button" id="done">Finish</button></form>
<p id="left"></p><textarea id="out" readonly hidden></textarea>
<script>
const ids={ids};
document.getElementById('done').onclick=()=>{{
 const d=new FormData(document.getElementById('f')),a={{}};
 ids.forEach(i=>{{if(d.has(i))a[i]=Number(d.get(i))}});
 const n=ids.length-Object.keys(a).length;
 document.getElementById('left').textContent=n?n+' not answered yet.':'Copy the line below and send it back.';
 const o=document.getElementById('out');o.hidden=!!n;o.value=JSON.stringify({{form:'{form}',answers:a}});
}};
</script></html>"""


def page(items: list[dict], form: str) -> str:
    chosen = [i for i in items if i["form"] == form]
    body = "".join(
        f'<fieldset><p><b>{n}.</b> {html.escape(i["question"])}</p>'
        + "".join(f'<label><input type="radio" name="{html.escape(i["id"])}" value="{k}"> {html.escape(c)}</label>'
                  for k, c in enumerate(i["choices"]))
        + "</fieldset>" for n, i in enumerate(chosen, 1))
    return PAGE.format(form=html.escape(form), count=len(chosen), minutes=round(len(chosen) * 0.4), body=body,
                       ids=json.dumps([i["id"] for i in chosen]))
