from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal


class Step(BaseModel):
    model_config = ConfigDict(extra="ignore")
    kind: Literal["tool", "response", "invalid"]
    tool: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    content: str = ""


class Decision(BaseModel):
    model_config = ConfigDict(extra="ignore")
    action: Literal["response", "tool", "multi_tool"]
    content: str = ""
    tool: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    steps: list[Step] = Field(default_factory=list)


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    ok: bool
    tool: str
    output: str


class ToolExecutionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class RuntimeErrorMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    code: str
    user_message: str
    technical_detail: str = ""

    def to_text(self) -> str:
        if self.technical_detail:
            return f"{self.user_message} ({self.code}) - {self.technical_detail}"
        return f"{self.user_message} ({self.code})"


def parse_decision_payload(data: dict[str, Any]) -> Decision:
    return Decision.model_validate(data)


def safe_parse_decision_payload(data: dict[str, Any]) -> tuple[Decision | None, str | None]:
    try:
        return parse_decision_payload(data), None
    except ValidationError as e:
        return None, str(e)
