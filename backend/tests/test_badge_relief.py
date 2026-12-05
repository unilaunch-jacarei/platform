import pytest

from backend.domains.badges.relief import normalize_relief


def test_normaliza_svg_para_mascara_monocromatica():
    result = normalize_relief(
        '<svg width="100" height="50"><g><path fill="#ff0000" d="M0 0h10v10z"/></g></svg>'
    )

    assert 'viewBox="0.0 0.0 100.0 50.0"' in result
    assert 'fill="black"' in result
    assert "#ff0000" not in result


@pytest.mark.parametrize(
    "source",
    [
        "<html></html>",
        '<svg viewBox="0 0 10 10"><script>alert(1)</script></svg>',
        '<svg viewBox="0 0 10 10"><path onclick="alert(1)" d="M0 0h1v1z"/></svg>',
        '<svg viewBox="0 0 10 10"><image href="https://example.com/x"/></svg>',
        '<svg viewBox="0 0 10 10"></svg>',
    ],
)
def test_rejeita_svg_inseguro_ou_sem_formas(source):
    with pytest.raises(ValueError):
        normalize_relief(source)


def test_aceita_ausencia_de_relevo():
    assert normalize_relief(None) is None
