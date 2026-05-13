import base64
from pydantic import BaseModel, field_validator, HttpUrl, model_validator
from typing import List, Literal, Union


class TextContent(BaseModel):
    type: Literal["text"]
    text: str


class ImageUrlInner(BaseModel):
    url: HttpUrl


class ImageUrlContent(BaseModel):
    type: Literal["image_url"]
    image_url: ImageUrlInner


class ImageBase64Inner(BaseModel):
    base64: str

    @field_validator("base64")
    def must_be_valid_base64_image(cls, v):
        if not v.startswith("data:image/"):
            raise ValueError("base64_str must start with 'data:image/' prefix")
        try:
            header, base64_data = v.split(",", 1)
        except ValueError:
            raise ValueError("base64_str must contain a comma separating header and data")
        if not header.endswith(";base64"):
            raise ValueError("base64_str header must end with ';base64'")
        try:
            base64.b64decode(base64_data, validate=True)
        except Exception:
            raise ValueError("base64_str contains invalid base64 encoded data")
        return v


class ImageBase64Content(BaseModel):
    type: Literal["image_base64"]
    image_base64: ImageBase64Inner


ContentItem = Union[TextContent, ImageUrlContent, ImageBase64Content]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: List[ContentItem]

    @model_validator(mode="after")
    def check_content_not_empty(self) -> "ChatMessage":
        if not self.content:
            raise ValueError("content must have at least one item")
        return self


class InferenceResponse(BaseModel):
    answer: str
