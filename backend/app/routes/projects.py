"""Project API routes."""
import os
import shutil
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..config import get_settings
from ..models import Project, Chapter, Block, GlossaryTerm, StyleGuide, Task
from ..models import ProjectStatus as DBProjectStatus
from ..schemas import (
    ProjectResponse, ProjectDetailResponse, ProjectListResponse,
    GlossaryTermCreate, GlossaryTermResponse, GlossaryBulkCreate,
    StyleGuideCreate, StyleGuideUpdate, StyleGuideResponse,
    TranslationRequest, CostEstimate, ExportRequest, ExportResponse,
    ChapterPreview, BlockResponse, BlockUpdate, ChapterDetailResponse,
    TranslationStyle, ExportFormat
)

router = APIRouter()
settings = get_settings()


def get_file_extension(filename: str) -> str:
    """Extract file extension."""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


SUPPORTED_FORMATS = {"epub", "txt", "md", "html", "htm"}


# ============== Project Endpoints ==============

@router.post("", response_model=ProjectResponse)
async def create_project(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    author: Optional[str] = Form(None),
    source_language: str = Form("zh"),
    target_language: str = Form("en"),
    db: Session = Depends(get_db)
):
    """Create a new translation project by uploading an ebook file."""
    # Validate file format
    ext = get_file_extension(file.filename or "")
    if ext not in SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {ext}. Supported: {SUPPORTED_FORMATS}"
        )
    
    # Save uploaded file
    upload_path = settings.upload_dir / f"{datetime.utcnow().timestamp()}_{file.filename}"
    os.makedirs(settings.upload_dir, exist_ok=True)
    
    with open(upload_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    # Create project
    project = Project(
        title=title or file.filename or "Untitled",
        author=author,
        source_language=source_language,
        target_language=target_language,
        source_file=str(upload_path),
        source_format=ext,
        status=DBProjectStatus.CREATED
    )
    
    db.add(project)
    db.commit()
    db.refresh(project)
    
    return project


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all translation projects."""
    total = db.query(Project).count()
    projects = db.query(Project)\
        .order_by(Project.created_at.desc())\
        .offset((page - 1) * page_size)\
        .limit(page_size)\
        .all()
    
    return ProjectListResponse(
        items=projects,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(project_id: int, db: Session = Depends(get_db)):
    """Get project details including chapters and glossary."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}")
async def delete_project(project_id: int, db: Session = Depends(get_db)):
    """Delete a project and all associated data."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Delete source file
    if os.path.exists(project.source_file):
        os.remove(project.source_file)
    
    db.delete(project)
    db.commit()
    
    return {"message": "Project deleted successfully"}


# ============== Glossary Endpoints ==============

@router.post("/{project_id}/glossary", response_model=GlossaryTermResponse)
async def add_glossary_term(
    project_id: int,
    term: GlossaryTermCreate,
    db: Session = Depends(get_db)
):
    """Add a glossary term to the project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    glossary_term = GlossaryTerm(
        project_id=project_id,
        **term.model_dump()
    )
    db.add(glossary_term)
    db.commit()
    db.refresh(glossary_term)
    
    return glossary_term


@router.post("/{project_id}/glossary/bulk", response_model=list[GlossaryTermResponse])
async def add_glossary_bulk(
    project_id: int,
    data: GlossaryBulkCreate,
    db: Session = Depends(get_db)
):
    """Add multiple glossary terms at once."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    terms = []
    for term_data in data.terms:
        term = GlossaryTerm(
            project_id=project_id,
            **term_data.model_dump()
        )
        db.add(term)
        terms.append(term)
    
    db.commit()
    for term in terms:
        db.refresh(term)
    
    return terms


@router.get("/{project_id}/glossary", response_model=list[GlossaryTermResponse])
async def get_glossary(project_id: int, db: Session = Depends(get_db)):
    """Get all glossary terms for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return project.glossary_terms


@router.delete("/{project_id}/glossary/{term_id}")
async def delete_glossary_term(
    project_id: int,
    term_id: int,
    db: Session = Depends(get_db)
):
    """Delete a glossary term."""
    term = db.query(GlossaryTerm).filter(
        GlossaryTerm.id == term_id,
        GlossaryTerm.project_id == project_id
    ).first()
    
    if not term:
        raise HTTPException(status_code=404, detail="Term not found")
    
    db.delete(term)
    db.commit()
    
    return {"message": "Term deleted successfully"}


# ============== Style Guide Endpoints ==============

@router.put("/{project_id}/style", response_model=StyleGuideResponse)
async def update_style_guide(
    project_id: int,
    style: StyleGuideUpdate,
    db: Session = Depends(get_db)
):
    """Create or update the style guide for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    existing = db.query(StyleGuide).filter(StyleGuide.project_id == project_id).first()
    
    if existing:
        for key, value in style.model_dump().items():
            setattr(existing, key, value)
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing
    else:
        style_guide = StyleGuide(
            project_id=project_id,
            **style.model_dump()
        )
        db.add(style_guide)
        db.commit()
        db.refresh(style_guide)
        return style_guide


@router.get("/{project_id}/style", response_model=StyleGuideResponse)
async def get_style_guide(project_id: int, db: Session = Depends(get_db)):
    """Get the style guide for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if not project.style_guide:
        raise HTTPException(status_code=404, detail="Style guide not configured")
    
    return project.style_guide


# ============== Translation Endpoints ==============

@router.get("/{project_id}/estimate", response_model=CostEstimate)
async def estimate_cost(project_id: int, db: Session = Depends(get_db)):
    """Estimate translation cost for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Calculate based on characters (rough estimate: 1 char ≈ 1.5 tokens for Chinese)
    total_chars = project.total_characters or 0
    estimated_tokens = int(total_chars * 1.5)
    
    # Input cost (source text)
    input_cost = (estimated_tokens / 1000) * settings.input_token_cost
    # Output cost (translated text, roughly same length)
    output_cost = (estimated_tokens / 1000) * settings.output_token_cost
    
    return CostEstimate(
        total_characters=total_chars,
        estimated_tokens=estimated_tokens,
        estimated_input_cost=round(input_cost, 4),
        estimated_output_cost=round(output_cost, 4),
        total_estimated_cost=round(input_cost + output_cost, 4),
        currency="USD"
    )


@router.post("/{project_id}/parse")
async def parse_project(project_id: int, db: Session = Depends(get_db)):
    """Parse the uploaded ebook into chapters and blocks."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.status != DBProjectStatus.CREATED:
        raise HTTPException(
            status_code=400,
            detail=f"Project already parsed. Current status: {project.status}"
        )
    
    # Import here to avoid circular imports
    from ..services.parser import BookParser
    from ..services.segmenter import Segmenter
    
    try:
        project.status = DBProjectStatus.PARSING
        db.commit()
        
        # Parse the ebook
        parser = BookParser()
        book_ir = parser.parse(project.source_file)
        
        # Update project metadata
        project.title = book_ir.metadata.get("title", project.title)
        project.author = book_ir.metadata.get("author", project.author)
        
        # Create chapters and blocks
        segmenter = Segmenter()
        total_chars = 0
        
        for idx, chapter_data in enumerate(book_ir.chapters):
            chapter = Chapter(
                project_id=project.id,
                title=chapter_data.get("title"),
                order=idx,
                status=DBProjectStatus.CREATED
            )
            db.add(chapter)
            db.flush()  # Get chapter.id
            
            # Segment into blocks - handles both structured blocks and raw content
            # EPUB provides "blocks" list, TXT/MD provides "content" string
            chapter_content = chapter_data.get("blocks") or chapter_data.get("content", "")
            blocks = segmenter.segment_chapter(chapter_content)
            
            for block_idx, block_data in enumerate(blocks):
                # Extract metadata for format preservation
                meta = block_data.get("meta", {}) or {}
                
                block = Block(
                    chapter_id=chapter.id,
                    block_type=block_data["type"],
                    order=block_idx,
                    source_text=block_data["text"],
                    # Format preservation fields
                    original_html=meta.get("original_html"),
                    tag_name=meta.get("tag_name"),
                    # Page tracking
                    page_number=meta.get("page_number"),
                    # Other metadata
                    rich_meta=meta,
                    skip_translation=block_data.get("skip", False)
                )
                db.add(block)
                total_chars += len(block_data["text"])
            
            chapter.block_count = len(blocks)
            chapter.character_count = sum(len(b["text"]) for b in blocks)
        
        project.total_chapters = len(book_ir.chapters)
        project.total_blocks = db.query(Block).join(Chapter).filter(
            Chapter.project_id == project.id
        ).count()
        project.total_characters = total_chars
        project.status = DBProjectStatus.PARSED
        
        db.commit()
        db.refresh(project)
        
        return {
            "message": "Parsing completed",
            "chapters": project.total_chapters,
            "blocks": project.total_blocks,
            "characters": project.total_characters
        }
        
    except Exception as e:
        project.status = DBProjectStatus.FAILED
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/translate")
async def start_translation(
    project_id: int,
    request: TranslationRequest,
    db: Session = Depends(get_db)
):
    """Start the translation process for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.status not in [DBProjectStatus.PARSED, DBProjectStatus.TRANSLATED]:
        raise HTTPException(
            status_code=400,
            detail=f"Project must be parsed first. Current status: {project.status}"
        )
    
    # Update style guide if custom instructions provided
    if request.custom_instructions:
        style_guide = project.style_guide or StyleGuide(project_id=project_id)
        style_guide.tone = request.style
        style_guide.custom_instructions = request.custom_instructions
        if not project.style_guide:
            db.add(style_guide)
        db.commit()
    
    # Create task record
    task = Task(
        project_id=project_id,
        task_type="translate",
        status="pending",
        progress=0.0,
        current_step="Queued for translation"
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    
    # Start Celery task
    from ..workers.tasks import translate_project
    celery_task = translate_project.delay(project_id, task.id)
    
    task.celery_task_id = celery_task.id
    project.status = DBProjectStatus.TRANSLATING
    db.commit()
    
    return {
        "message": "Translation started",
        "task_id": task.id,
        "celery_task_id": celery_task.id
    }


# ============== Preview Endpoints ==============

@router.get("/{project_id}/chapters", response_model=list[ChapterDetailResponse])
async def get_chapters(project_id: int, db: Session = Depends(get_db)):
    """Get all chapters for a project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return project.chapters


@router.get("/{project_id}/preview/{chapter_id}", response_model=ChapterPreview)
async def preview_chapter(
    project_id: int,
    chapter_id: int,
    db: Session = Depends(get_db)
):
    """Preview a translated chapter with all blocks."""
    chapter = db.query(Chapter).filter(
        Chapter.id == chapter_id,
        Chapter.project_id == project_id
    ).first()
    
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    blocks = db.query(Block).filter(Block.chapter_id == chapter_id)\
        .order_by(Block.order).all()
    
    translated_count = sum(1 for b in blocks if b.is_translated)
    progress = translated_count / len(blocks) if blocks else 0.0
    
    return ChapterPreview(
        chapter_id=chapter.id,
        title=chapter.title,
        blocks=blocks,
        translation_progress=progress
    )


@router.patch("/{project_id}/blocks/{block_id}", response_model=BlockResponse)
async def update_block(
    project_id: int,
    block_id: int,
    update: BlockUpdate,
    db: Session = Depends(get_db)
):
    """Update a block's translated text (for manual editing)."""
    block = db.query(Block).join(Chapter).filter(
        Block.id == block_id,
        Chapter.project_id == project_id
    ).first()
    
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    
    if update.translated_text is not None:
        block.translated_text = update.translated_text
        block.is_translated = True
        block.translated_at = datetime.utcnow()
    
    if update.skip_translation is not None:
        block.skip_translation = update.skip_translation
    
    db.commit()
    db.refresh(block)
    
    return block


# ============== Page Navigation Endpoints ==============

@router.get("/{project_id}/pages")
async def get_pages(project_id: int, db: Session = Depends(get_db)):
    """Get list of pages with their block counts."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get all blocks with page numbers
    from sqlalchemy import func
    
    page_stats = db.query(
        Block.page_number,
        func.count(Block.id).label("block_count"),
        func.sum(func.length(Block.source_text)).label("char_count")
    ).join(Chapter).filter(
        Chapter.project_id == project_id,
        Block.page_number.isnot(None)
    ).group_by(Block.page_number).order_by(Block.page_number).all()
    
    pages = [
        {
            "page_number": stat.page_number,
            "block_count": stat.block_count,
            "character_count": stat.char_count or 0
        }
        for stat in page_stats
    ]
    
    # Get total pages
    total_pages = max((p["page_number"] for p in pages), default=0)
    
    return {
        "total_pages": total_pages,
        "pages": pages
    }


@router.get("/{project_id}/page/{page_num}", response_model=list[BlockResponse])
async def get_page_blocks(
    project_id: int,
    page_num: int,
    db: Session = Depends(get_db)
):
    """Get all blocks for a specific page."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    blocks = db.query(Block).join(Chapter).filter(
        Chapter.project_id == project_id,
        Block.page_number == page_num
    ).order_by(Chapter.order, Block.order).all()
    
    return blocks


# ============== Export Endpoints ==============

@router.post("/{project_id}/export", response_model=ExportResponse)
async def export_project(
    project_id: int,
    request: ExportRequest,
    db: Session = Depends(get_db)
):
    """Export the translated project to a file."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if project.status not in [DBProjectStatus.TRANSLATED, DBProjectStatus.COMPLETED]:
        raise HTTPException(
            status_code=400,
            detail="Project must be translated before export"
        )
    
    from ..services.exporter import Exporter
    
    exporter = Exporter()
    output_path = exporter.export(project, db, request.format)
    
    # Get file size
    file_size = os.path.getsize(output_path)
    
    # Generate download URL
    filename = os.path.basename(output_path)
    download_url = f"/exports/{filename}"
    
    project.status = DBProjectStatus.COMPLETED
    project.completed_at = datetime.utcnow()
    db.commit()
    
    return ExportResponse(
        download_url=download_url,
        format=request.format,
        file_size=file_size,
        created_at=datetime.utcnow()
    )
