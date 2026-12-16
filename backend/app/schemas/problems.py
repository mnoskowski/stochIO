from pydantic import BaseModel, Field


class ModesResponse(BaseModel):
    modes: list[str]


class ProblemIssueResponse(BaseModel):
    generator_key: str
    prompt_latex: str
    unit: str
    sig_figs: int
    token: str


class ProblemCheckRequest(BaseModel):
    token: str = Field(min_length=1)
    answer: float = Field(allow_inf_nan=False)


class ProblemCheckResponse(BaseModel):
    is_correct: bool
    correct_answer: float
    unit: str
    solution_latex: str
    duration_ms: int
    recorded: bool


class GeneratorStats(BaseModel):
    generator_key: str
    attempts: int
    correct: int
    accuracy: float
    avg_duration_ms: int


class UserStatsResponse(BaseModel):
    total_attempts: int
    total_correct: int
    by_generator: list[GeneratorStats]
