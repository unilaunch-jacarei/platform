"""Renderização do subconjunto de markdown aceito pela plataforma.

Uma única implementação serve a descrição da Tarefa, os Comentários de tarefa e
a prévia de edição: markdown vira HTML e o HTML é sanitizado com lista fechada de
tags e atributos antes de sair do servidor.
"""

import nh3
from markdown_it import MarkdownIt

MAX_MARKDOWN_LENGTH = 20_000

ALLOWED_TAGS = frozenset(
    {
        "a",
        "blockquote",
        "br",
        "code",
        "del",
        "em",
        "hr",
        "li",
        "ol",
        "p",
        "pre",
        "s",
        "strong",
        "ul",
    }
)

ALLOWED_ATTRIBUTES = {"a": {"href", "title"}}

_markdown = MarkdownIt(
    "commonmark",
    {"html": False, "breaks": True, "linkify": False, "typographer": False},
)
# Imagem embutida não faz parte do subconjunto: o markdown aparece como texto.
_markdown.disable("image")


def render_markdown(text: str | None) -> str | None:
    """Converte markdown em HTML sanitizado; texto vazio vira `None`.

    O limite de tamanho é validado na escrita: um texto legado acima dele
    continua sendo lido em vez de derrubar a leitura.
    """
    if text is None:
        return None
    if not text.strip():
        return None

    return nh3.clean(
        _markdown.render(text),
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes={"http", "https", "mailto"},
        link_rel="nofollow noopener noreferrer",
        clean_content_tags={"script", "style"},
    )
