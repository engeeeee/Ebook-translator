"""Database models for the ebook translator."""
from datetime import datetime
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Float, 
    ForeignKey, JSON, Enum as SQLEnum, Boolean
)
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


class ProjectStatus(str, Enum):
    """Project status enum."""
    CREATED = "created"
    PARSING = "parsing"
    PARSED = "parsed"
    TRANSLATING = "translating"
    TRANSLATED = "translated"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"


class BlockType(str, Enum):
    """Block type enum."""
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST = "list"
    QUOTE = "quote"
    CODE = "code"
    FOOTNOTE = "footnote"
    IMAGE = "image"


class TranslationStyle(str, Enum):
    """Translation style enum."""
    FORMAL = "formal"
    CASUAL = "casual"
    ACADEMIC = "academic"
    FICTION = "fiction"
    TECHNICAL = "technical"


class Project(Base):
    """Project model - represents an ebook translation project."""
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    author = Column(String(255), nullable=True)
    source_language = Column(String(10), default="zh")
    target_language = Column(String(10), default="en")
    source_file = Column(String(500), nullable=False)
    source_format = Column(String(20), nullable=False)
    status = Column(SQLEnum(ProjectStatus), default=ProjectStatus.CREATED)
    
    # Metadata
    total_chapters = Column(Integer, default=0)
    total_blocks = Column(Integer, default=0)
    total_characters = Column(Integer, default=0)
    
    # Cost tracking
    estimated_cost = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    chapters = relationship("Chapter", back_populates="project", cascade="all, delete-orphan")
    glossary_terms = relationship("GlossaryTerm", back_populates="project", cascade="all, delete-orphan")
    style_guide = relationship("StyleGuide", back_populates="project", uselist=False, cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")


class Chapter(Base):
    """Chapter model - represents a chapter in the ebook."""
    __tablename__ = "chapters"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    title = Column(String(500), nullable=True)
    order = Column(Integer, nullable=False)
    status = Column(SQLEnum(ProjectStatus), default=ProjectStatus.CREATED)
    
    # Stats
    block_count = Column(Integer, default=0)
    character_count = Column(Integer, default=0)
    translated_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = relationship("Project", back_populates="chapters")
    blocks = relationship("Block", back_populates="chapter", cascade="all, delete-orphan")


class Block(Base):
    """Block model - represents a translatable text block."""
    __tablename__ = "blocks"
    
    id = Column(Integer, primary_key=True, index=True)
    chapter_id = Column(Integer, ForeignKey("chapters.id"), nullable=False)
    block_type = Column(SQLEnum(BlockType), default=BlockType.PARAGRAPH)
    order = Column(Integer, nullable=False)
    
    # Content
    source_text = Column(Text, nullable=False)
    translated_text = Column(Text, nullable=True)
    
    # Format preservation - store original HTML structure
    original_html = Column(Text, nullable=True)  # Original HTML markup
    tag_name = Column(String(50), nullable=True)  # Original tag name (p, h1, div, etc.)
    
    # Page tracking
    page_number = Column(Integer, nullable=True)  # Page number (from source or virtual)
    
    # Rich metadata (HTML tags, styles, etc.)
    rich_meta = Column(JSON, nullable=True)
    
    # Translation metadata
    is_translated = Column(Boolean, default=False)
    skip_translation = Column(Boolean, default=False)  # For code blocks, etc.
    tokens_used = Column(Integer, default=0)
    translation_time = Column(Float, default=0.0)
    retry_count = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    translated_at = Column(DateTime, nullable=True)
    
    # Relationships
    chapter = relationship("Chapter", back_populates="blocks")


class GlossaryTerm(Base):
    """Glossary term model - custom term translations."""
    __tablename__ = "glossary_terms"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    
    source_term = Column(String(255), nullable=False)
    target_term = Column(String(255), nullable=False)
    category = Column(String(50), nullable=True)  # character, place, organization, term
    notes = Column(Text, nullable=True)
    case_sensitive = Column(Boolean, default=False)
    is_regex = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    project = relationship("Project", back_populates="glossary_terms")


class StyleGuide(Base):
    """Style guide model - translation style preferences."""
    __tablename__ = "style_guides"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, unique=True)
    
    # Style settings
    tone = Column(SQLEnum(TranslationStyle), default=TranslationStyle.FORMAL)
    quote_style = Column(String(20), default="double")  # double, single, guillemet
    
    # Preferences (JSON for flexibility)
    preferences = Column(JSON, default=dict)
    # Example: {"tense": "past", "person": "third", "avoid": ["machine translation tone"]}
    
    # Custom instructions
    custom_instructions = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    project = relationship("Project", back_populates="style_guide")


class Task(Base):
    """Task model - async task tracking."""
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    celery_task_id = Column(String(100), nullable=True)
    
    task_type = Column(String(50), nullable=False)  # translate, export
    status = Column(String(20), default="pending")  # pending, running, completed, failed
    
    # Progress tracking
    progress = Column(Float, default=0.0)  # 0.0 to 1.0
    current_step = Column(String(255), nullable=True)
    
    # Results
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    project = relationship("Project", back_populates="tasks")
