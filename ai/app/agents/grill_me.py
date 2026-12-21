from pydantic import BaseModel

from .. import llm
from ..prompt_registry import load_prompt


class GrillTurn(BaseModel):
    challenge: str
    question: str


async def respond(history: list[str]) -> str:
    result = await llm.structured(
        load_prompt("grill_me"),
        "\n".join(history),
        GrillTurn,
    )
    return f"{result.challenge}\n\n{result.question}"
