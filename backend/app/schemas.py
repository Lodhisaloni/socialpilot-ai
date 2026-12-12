from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class AuthIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
class TokenOut(BaseModel): access_token: str; token_type: str = "bearer"
class GenerateIn(BaseModel):
    business_name: str = Field(min_length=1, max_length=180)
    business_details: str = Field(default="", max_length=3000)
    topic: str = Field(min_length=3, max_length=300)
    audience: str = Field(default="General audience", max_length=240)
    tone: str = Field(default="Professional", max_length=80)
    platform: str = Field(default="Instagram", pattern="^(Instagram|Facebook)$")
class PostUpdate(BaseModel):
    caption: str = Field(min_length=1, max_length=5000)
    hashtags: list[str] = Field(default_factory=list, max_length=30)
    cta: str = Field(default="", max_length=500)
class ScheduleIn(BaseModel): scheduled_at: datetime
class RejectIn(BaseModel): note: str = Field(default="", max_length=1000)
class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; business_name: str; topic: str; platform: str; caption: str
    hashtags: list[str]; cta: str; status: str; approved: bool
    scheduled_at: datetime | None; published_at: datetime | None
    retry_count: int; last_error: str | None; created_at: datetime
