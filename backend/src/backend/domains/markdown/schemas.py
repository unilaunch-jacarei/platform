from pydantic import BaseModel, ConfigDict, field_validator

from backend.markdown import MAX_MARKDOWN_LENGTH

MARKDOWN_TOO_LONG = "O texto pode ter no máximo 20.000 caracteres."


class MarkdownPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = ""

    @field_validator("text")
    @classmethod
    def reject_long_text(cls, value: str) -> str:
        if len(value) > MAX_MARKDOWN_LENGTH:
            raise ValueError(MARKDOWN_TOO_LONG)
        return value


class MarkdownPreviewRead(BaseModel):
    html: str | None
