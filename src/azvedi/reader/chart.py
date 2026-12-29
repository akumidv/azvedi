"""Prepare an HTML chart for serving: the reader's own Plotly, and the height a frame needs (R56.5, R56.8)."""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).parent / "static"

_SCRIPT = re.compile(rb"<script\b[^>]*>", re.IGNORECASE)
_PLOTLY = re.compile(rb"https://cdn\.plot\.ly/plotly-([0-9][0-9A-Za-z.\-]*)\.min\.js")
# What a browser checks on a script from another origin; the reader's own copy is loaded without it.
_CHECKS = re.compile(rb"\s(?:integrity|crossorigin)(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'))?", re.IGNORECASE)

# The frame has an origin of its own, so the page cannot read it: the chart reports its height itself.
_REPORT = b"""<script>(function(){
var timer=null;
function send(){
  parent.postMessage({type:'azvedi-embed',
    height:Math.ceil(document.documentElement.getBoundingClientRect().height),
    plotly:typeof Plotly!=='undefined',
    expects:!!document.querySelector('script[src*="plotly"]')},'*');
}
function later(){clearTimeout(timer);timer=setTimeout(send,120);}
window.addEventListener('load',function(){send();setTimeout(send,500);setTimeout(send,2500);});
window.addEventListener('resize',later);
if(window.ResizeObserver)new ResizeObserver(later).observe(document.documentElement);
})();</script>
"""


def prepare(page: bytes, *, embed: bool) -> bytes:
    """Return the chart with a shipped Plotly version loaded from the reader; `embed` adds the height report."""
    page = _SCRIPT.sub(_local, page)
    if not embed:
        return page
    close = page.lower().rfind(b"</body>")
    close = len(page) if close == -1 else close
    return page[:close] + _REPORT + page[close:]


def _local(tag: re.Match[bytes]) -> bytes:
    address = _PLOTLY.search(tag[0])
    if address is None:
        return tag[0]
    name = f"plotly-{address[1].decode('ascii')}.min.js"
    if not (STATIC / "vendor" / name).is_file():
        return tag[0]
    local = tag[0].replace(address[0], f"/static/vendor/{name}".encode("ascii"))
    return _CHECKS.sub(b"", local)
