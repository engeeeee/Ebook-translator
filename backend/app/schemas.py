"""Pydantic schemas for API request/response validation."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


# ============== Enums ==============

class ProjectStatus(str, Enum):
    CREATED = "created"
    PARSING = "parsing"
    PARSED = "parsed"
    TRANSLATING = "translating"
    TRANSLATED = "translated"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"


class BlockType(str, Enum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST = "list"
    QUOTE = "quote"
    CODE = "code"
    FOOTNOTE = "footnote"
    IMAGE = "image"


class TranslationStyle(str, Enum):
    FORMAL = "formal"
    CASUAL = "casual"
    ACADEMIC = "academic"
    FICTION = "fiction"
    TECHNICAL = "technical"


class ExportFormat(str, Enum):
    HTML = "html"
    EPUB = "epub"


# ============== Glossary ==============

class GlossaryTermBase(BaseModel):
    source_term: str = Field(..., min_length=1, max_length=255)
    target_term: str = Field(..., min_length=1, max_length=255)
    category: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    case_sensitive: bool = False
    is_regex: bool = False


class GlossaryTermCreate(GlossaryTermBase):
    pass


class GlossaryTermResponse(GlossaryTermBase):
    id: int
    project_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class GlossaryBulkCreate(BaseModel):
    terms: List[GlossaryTermCreate]


# ============== Style Guide ==============

class StyleGuideBase(BaseModel):
    tone: TranslationStyle = TranslationStyle.FORMAL
    quote_style: str = Field("double", pattern="^(double|single|guillemet)$")
    preferences: Dict[str, Any] = Field(default_factory=dict)
    custom_instructions: Optional[str] = None


class StyleGuideCreate(StyleGuideBase):
    pass


class StyleGuideUpdate(StyleGuideBase):
    pass


class StyleGuideResponse(StyleGuideBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============== Block ==============

class BlockBase(BaseModel):
    block_type: BlockType
    order: int
    source_text: str
    rich_meta: Optional[Dict[str, Any]] = None


class BlockResponse(BlockBase):
    id: int
    chapter_id: int
    translated_text: Optional[str] = None
    is_translated: bool = False
    skip_translation: bool = False
    tokens_used: int = 0
    # Format preservation
    original_html: Optional[str] = None
    tag_name: Optional[str] = None
    # Page tracking
    page_number: Optional[int] = None
    created_at: datetime
    translated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BlockUpdate(BaseModel):
    translated_text: Optional[str] = None
    skip_translation: Optional[bool] = None


# ============== Chapter ==============

class ChapterBase(BaseModel):
    title: Optional[str] = None
    order: int


class ChapterResponse(ChapterBase):
    id: int
    project_id: int
    status: ProjectStatus
    block_count: int = 0
    character_count: int = 0
    translated_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChapterDetailResponse(ChapterResponse):
    blocks: List[BlockResponse] = []


# ============== Project ==============

class ProjectBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    author: Optional[str] = Field(None, max_length=255)
    source_language: str = Field("zh", max_length=10)
    target_language: str = Field("en", max_length=10)


class ProjectCreate(ProjectBase):
    pass


class ProjectResponse(ProjectBase):
    id: int
    source_file: str
    source_format: str
    status: ProjectStatus
    total_chapters: int = 0
    total_blocks: int = 0
    total_characters: int = 0
    estimated_cost: float = 0.0
    actual_cost: float = 0.0
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProjectDetailResponse(ProjectResponse):
    chapters: List[ChapterResponse] = []
    glossary_terms: List[GlossaryTermResponse] = []
    style_guide: Optional[StyleGuideResponse] = None


class ProjectListResponse(BaseModel):
    items: List[ProjectResponse]
    total: int
    page: int
    page_size: int


# ============== Task ==============

class TaskResponse(BaseModel):
    id: int
    project_id: int
    celery_task_id: Optional[str] = None
    task_type: str
    status: str
    progress: float = 0.0
    current_step: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ============== Translation Request ==============

class TranslationRequest(BaseModel):
    """Request to start translation."""
    style: TranslationStyle = TranslationStyle.FORMAL
    custom_instructions: Optional[str] = None
    skip_code_blocks: bool = True
    include_review_pass: bool = False  # For v2


class CostEstimate(BaseModel):
    """Cost estimation response."""
    total_characters: int
    estimated_tokens: int
    estimated_input_cost: float
    estimated_output_cost: float
    total_estimated_cost: float
    currency: str = "USD"


# ============== Export ==============

class ExportRequest(BaseModel):
    format: ExportFormat = ExportFormat.HTML


class ExportResponse(BaseModel):
    download_url: str
    format: ExportFormat
    file_size: int
    created_at: datetime


# ============== QA Report ==============

class QAIssue(BaseModel):
    block_id: int
    chapter_id: int
    issue_type: str  # glossary_violation, untranslated, missing, format_error
    severity: str  # warning, error
    description: str
    source_text: Optional[str] = None
    translated_text: Optional[str] = None


class QAReport(BaseModel):
    project_id: int
    total_issues: int
    issues_by_type: Dict[str, int]
    issues: List[QAIssue]
    generated_at: datetime


# ============== Preview ==============

class ChapterPreview(BaseModel):
    chapter_id: int
    title: Optional[str]
    blocks: List[BlockResponse]
    translation_progress: float  # 0.0 to 1.0
