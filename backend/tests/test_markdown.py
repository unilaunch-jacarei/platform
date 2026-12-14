from backend.markdown import render_markdown


def test_renderiza_o_subconjunto_gfm() -> None:
    html = render_markdown(
        "**negrito** e *itálico*\n\n"
        "- primeiro\n"
        "- segundo\n\n"
        "> combinado\n\n"
        "`pip install`\n\n"
        "```python\nprint('oi')\n```\n\n"
        "[documentação](https://example.com/docs)"
    )

    assert html is not None
    assert "<strong>negrito</strong>" in html
    assert "<em>itálico</em>" in html
    assert "<ul>" in html and html.count("<li>") == 2
    assert "<blockquote>" in html
    assert "<code>pip install</code>" in html
    assert "<pre><code" in html
    assert '<a href="https://example.com/docs"' in html
    assert 'rel="nofollow noopener noreferrer"' in html


def test_preserva_quebras_de_linha() -> None:
    html = render_markdown("linha um\nlinha dois")

    assert html is not None
    assert "<br" in html


def test_html_cru_aparece_como_texto() -> None:
    html = render_markdown('<b>forte</b> e <div class="x">bloco</div>')

    assert html is not None
    assert "<b>" not in html
    assert "<div" not in html
    assert "&lt;b&gt;forte&lt;/b&gt;" in html


def test_script_nao_e_executado() -> None:
    html = render_markdown('<script>alert("xss")</script>\n\n<img src=x onerror=alert(1)>')

    assert html is not None
    assert "<script" not in html
    assert "<img" not in html
    assert "alert(&quot;xss&quot;)" in html or "alert(" in html


def test_imagem_embutida_nao_entra_na_pagina() -> None:
    html = render_markdown("![foto](https://example.com/foto.png)")

    assert html is not None
    assert "<img" not in html
    assert "foto" in html


def test_link_perigoso_nao_vira_href() -> None:
    html = render_markdown(
        "[clique](javascript:alert(1)) e [outro](data:text/html;base64,PHNjcmlwdD4=)"
    )

    assert html is not None
    assert "<a" not in html
    assert "href=" not in html


def test_link_com_atributos_injetados_e_limpo() -> None:
    html = render_markdown('[x](https://example.com "título") <a href="https://a.b">solto</a>')

    assert html is not None
    assert "onclick" not in html
    assert html.count("<a ") == 1


def test_texto_vazio_vira_none() -> None:
    assert render_markdown(None) is None
    assert render_markdown("") is None
    assert render_markdown("   \n\n  ") is None


def test_renderiza_texto_legado_acima_do_limite_de_escrita() -> None:
    html = render_markdown("a" * 20_001)

    assert html is not None
    assert html.startswith("<p>")
    assert len(html) >= 20_001
