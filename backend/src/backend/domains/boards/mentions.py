"""Resolução das **Menções** do texto de um Comentário de tarefa.

O servidor resolve as menções a partir do markdown cru, aceitando apenas quem é
membro do Quadro. O texto continua legível e sem HTML, e as menções ficam na
relação própria. Nomes iguais mencionam as duas pessoas; o nome mais longo vence
o prefixo de outro membro, então ``@Ana Paula`` menciona Ana Paula e não Ana.
"""

import uuid
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class MentionCandidate:
    """Pessoa do Quadro que pode ser mencionada, com o nome exibido na interface."""

    user_id: uuid.UUID
    name: str


def mention_display_name(nome: str | None, email: str | None) -> str:
    """Nome público da pessoa mencionada, igual ao do ADR 0003."""
    return (nome or "").strip() or (email or "").strip() or "Pessoa da comunidade"


def find_mentions(text: str, candidates: Sequence[MentionCandidate]) -> list[uuid.UUID]:
    """Devolve, na ordem em que aparecem, as pessoas mencionadas no texto."""
    # `lower()` preserva o comprimento, então o índice do fim do nome segue válido.
    names = sorted(
        ((candidate.name.lower(), candidate) for candidate in candidates if candidate.name),
        key=lambda entry: len(entry[0]),
        reverse=True,
    )
    mentions: list[uuid.UUID] = []
    position = 0
    while True:
        at = text.find("@", position)
        if at < 0:
            return mentions
        rest = text[at + 1 :]
        if at > 0 and text[at - 1].isalnum():
            position = at + 1
            continue

        matched = _match_names(rest, names)
        if not matched:
            position = at + 1
            continue

        length, people = matched
        for candidate in people:
            if candidate.user_id not in mentions:
                mentions.append(candidate.user_id)
        position = at + 1 + length


def _match_names(
    rest: str, names: Iterable[tuple[str, MentionCandidate]]
) -> tuple[int, list[MentionCandidate]] | None:
    """Encontra o nome mais longo que casa no início de ``rest`` e fecha a palavra."""
    lowered = rest.lower()
    matched_length = 0
    matched: list[MentionCandidate] = []
    for name, candidate in names:
        if lowered[: len(name)] != name or not _ends_word(rest, len(name)):
            continue
        if len(name) > matched_length:
            matched_length = len(name)
            matched = [candidate]
        elif len(name) == matched_length and candidate not in matched:
            matched.append(candidate)
    if not matched:
        return None
    return matched_length, matched


def _ends_word(text: str, length: int) -> bool:
    return len(text) == length or not text[length].isalnum()
