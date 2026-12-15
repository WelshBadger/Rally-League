"""David James' results site: results.djames.org.uk. Same Tynemouth Computer Services software
as the BTRDA site, so the parser is shared (see tynecomp.py for the page shapes).

robots.txt (checked 2026-12-15): Allow: / for generic agents, with a Cloudflare Content-Signal of
search=yes, ai-train=no, use=reference. Rally League builds a results database and ranking, it does
NOT train AI models on this content; keep it that way. Runtime robots.txt checks still apply.
"""
from .tynecomp import TynecompAdapter


class DjamesAdapter(TynecompAdapter):
    slug = "djames"
    base = "https://results.djames.org.uk/results"
