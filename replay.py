"""Package the timed API recording for offline viewing in a browser."""
import json,html,re
from pathlib import Path
lines=Path('walkthrough.cast').read_text().splitlines()
frames=[json.loads(line) for line in lines[1:]]
assert len(frames)==8 and all(a[0]<b[0] for a,b in zip(frames,frames[1:]))
body=''.join(f'<pre hidden data-time="{t}">'+html.escape(re.sub(r'\x1b\[[\d;]*[a-zA-Z]','',s.replace('\r','')))+'</pre>' for t,_,s in frames)
Path('walkthrough.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ledger Lens | API walkthrough</title>
<style>body{margin:5vw auto;max-width:900px;padding:20px;background:#f3f5f6;font:16px system-ui;color:#143544}pre{background:#092c35;color:#e7fffa;border-radius:14px;padding:28px;white-space:pre-wrap;min-height:360px;font:16px/1.45 monospace}pre:first-line{color:#6fecd3;font-weight:bold}button{border:0;padding:10px;background:#09695f;color:white;border-radius:8px}input{width:75%;accent-color:#09695f}</style>
<h1>Ledger Lens</h1><p>Recorded API walkthrough · Synthetic invoices · In-process FastAPI</p>'''+body+'''
<button>Pause</button> <input type="range" aria-label="Playback position" min="0" step="0.01" value="0">
<script>
const frames=[...document.querySelectorAll('pre')],bar=document.querySelector('input'),button=document.querySelector('button')
let playing=true,last=performance.now()
bar.max=Number(frames.at(-1).dataset.time)+1
function render(){const current=frames.filter(el=>+el.dataset.time<=+bar.value).at(-1)||frames[0]
frames.forEach(el=>el.hidden=el!==current)
if(+bar.value>=+bar.max)playing=false
button.textContent=playing?'Pause':+bar.value>=+bar.max?'Replay':'Play'}
button.onclick=()=>{if(+bar.value>=+bar.max)bar.value=0;playing=!playing;render()}
bar.oninput=render
setInterval(()=>{let now=performance.now();if(playing)bar.value=+bar.value+(now-last)/1000;last=now;render()},50)
render()
</script></html>''')
