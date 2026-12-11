"""MkDocs hook: a link from a page to a file of the package is shown as its text.

A reference page names a definition of the package by a link to the line that
holds it. The target of the link is the path from the page to the module's
file, so that the link opens the file in a checkout and on GitHub, and
``docs/_hooks/reference_pages.py`` writes the line. The site holds no file
of the package: MkDocs reports such a link as a target that is not found,
and the published page would hold a link that reaches nothing. The hook
therefore gives the renderer the text of each such link without the link.
The source files are unchanged.

Registered in ``mkdocs.yml`` under ``hooks:``.
"""

import re

# A link whose target is a path from the page, through one or more parent
# folders, to a file under `packages/`:
# [`law_tree`](../../../packages/bellman/bellman/distributions/families.py#L788)
_SOURCE_LINK = re.compile(r"\[(?P<text>[^\]]+)\]\((?:\.\./)+packages/[^)\s]+\)")


def on_page_markdown(markdown, **kwargs):  # noqa: D401 (MkDocs hook signature)
    """The page's text with each link to a file of the package replaced by
    the text of the link."""
    if "packages/" not in markdown:
        return markdown
    return _SOURCE_LINK.sub(lambda match: match["text"], markdown)
