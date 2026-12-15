"""Source adapters. Each module defines one SourceAdapter subclass.

Adding a source: write adapters/<slug>.py, register it below, then enable it in
config.SOURCES_ENABLED once its terms and robots.txt have been reviewed.
"""
from ..base import SourceAdapter
from .djames import DjamesAdapter
from .template import TemplateAdapter
from .tynecomp import TynecompAdapter

# slug -> adapter class
REGISTRY: dict[str, type[SourceAdapter]] = {
    # "ewrc": EwrcAdapter,  # written only once eWRC permits automated access / provides a feed
    "tynecomp": TynecompAdapter,
    "djames": DjamesAdapter,
    "template": TemplateAdapter,
}
