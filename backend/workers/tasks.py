"""Celery tasks for async processing."""
from datetime import datetime
from typing import Optional

from celery import shared_task
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Project, Chapter, Block, Task, GlossaryTerm, StyleGuide
from app.models import ProjectStatus
from app.services.translator import Translator
from app.services.postprocess import PostProcessor
from app.services.qa import QAEngine


def get_db() -> Session:
    """Get database session for worker."""
    return SessionLocal()


@shared_task(bind=True)
def translate_project(self, project_id: int, task_id: int) -> dict:
    """
    Translate all chapters in a project.
    
    Args:
        project_id: Project to translate
        task_id: Task record for progress tracking
    
    Returns:
        Summary of translation results
    """
    db = get_db()
    
    try:
        # Get project and task
        project = db.query(Project).filter(Project.id == project_id).first()
        task = db.query(Task).filter(Task.id == task_id).first()
        
        if not project or not task:
            return {"error": "Project or task not found"}
        
        # Update task status
        task.status = "running"
        task.started_at = datetime.utcnow()
        task.current_step = "Initializing translation"
        db.commit()
        
        # Get glossary and style guide
        glossary = db.query(GlossaryTerm).filter(
            GlossaryTerm.project_id == project_id
        ).all()
        glossary_list = [
            {
                "source_term": t.source_term,
                "target_term": t.target_term,
                "category": t.category,
                "notes": t.notes,
                "case_sensitive": t.case_sensitive,
            }
            for t in glossary
        ]
        
        style_guide = db.query(StyleGuide).filter(
            StyleGuide.project_id == project_id
        ).first()
        style_dict = None
        if style_guide:
            style_dict = {
                "tone": style_guide.tone.value if hasattr(style_guide.tone, 'value') else style_guide.tone,
                "quote_style": style_guide.quote_style,
                "preferences": style_guide.preferences or {},
                "custom_instructions": style_guide.custom_instructions,
            }
        
        # Initialize services
        translator = Translator()
        postprocessor = PostProcessor()
        
        # Get all chapters
        chapters = db.query(Chapter).filter(
            Chapter.project_id == project_id
        ).order_by(Chapter.order).all()
        
        total_blocks = sum(ch.block_count for ch in chapters)
        translated_count = 0
        total_cost = 0.0
        errors = []
        
        # Process each chapter
        for chapter in chapters:
            task.current_step = f"Translating chapter: {chapter.title or f'Chapter {chapter.order + 1}'}"
            db.commit()
            
            # Get blocks for this chapter
            blocks = db.query(Block).filter(
                Block.chapter_id == chapter.id
            ).order_by(Block.order).all()
            
            # Track recent translations for context
            recent_translations = []
            
            for block in blocks:
                if block.skip_translation or block.is_translated:
                    translated_count += 1
                    continue
                
                try:
                    # Translate block
                    result = translator.translate_block(
                        source_text=block.source_text,
                        block_type=block.block_type.value if hasattr(block.block_type, 'value') else block.block_type,
                        glossary=glossary_list,
                        style_guide=style_dict,
                        chapter_title=chapter.title,
                        recent_translations=recent_translations[-3:],
                    )
                    
                    # Post-process
                    processed_text = postprocessor.process(
                        result.translated_text,
                        glossary=glossary_list,
                        quote_style=style_dict.get("quote_style", "double") if style_dict else "double"
                    )
                    
                    # Update block
                    block.translated_text = processed_text
                    block.is_translated = True
                    block.tokens_used = result.tokens_used
                    block.translation_time = result.translation_time
                    block.retry_count = result.retries
                    block.translated_at = datetime.utcnow()
                    
                    total_cost += result.cost
                    
                    # Add to recent translations
                    recent_translations.append({
                        "source": block.source_text[:100],
                        "target": processed_text[:100],
                    })
                    
                except Exception as e:
                    errors.append({
                        "block_id": block.id,
                        "error": str(e)
                    })
                
                translated_count += 1
                
                # Update progress
                progress = translated_count / total_blocks if total_blocks > 0 else 1.0
                task.progress = progress
                db.commit()
            
            # Mark chapter as translated
            chapter.translated_count = db.query(Block).filter(
                Block.chapter_id == chapter.id,
                Block.is_translated == True
            ).count()
            chapter.status = ProjectStatus.TRANSLATED
            db.commit()
        
        # Update project status
        project.status = ProjectStatus.TRANSLATED
        project.actual_cost = total_cost
        
        # Update task
        task.status = "completed"
        task.progress = 1.0
        task.completed_at = datetime.utcnow()
        task.current_step = "Translation completed"
        task.result = {
            "translated_blocks": translated_count,
            "total_cost": round(total_cost, 4),
            "errors": len(errors),
        }
        
        if errors:
            task.error_message = f"{len(errors)} blocks failed to translate"
        
        db.commit()
        
        return {
            "success": True,
            "translated_blocks": translated_count,
            "total_cost": round(total_cost, 4),
            "errors": errors,
        }
        
    except Exception as e:
        # Handle failure
        task = db.query(Task).filter(Task.id == task_id).first()
        if task:
            task.status = "failed"
            task.error_message = str(e)
            task.completed_at = datetime.utcnow()
        
        project = db.query(Project).filter(Project.id == project_id).first()
        if project:
            project.status = ProjectStatus.FAILED
        
        db.commit()
        
        return {"error": str(e)}
    
    finally:
        db.close()


@shared_task(bind=True)
def run_qa_check(self, project_id: int) -> dict:
    """
    Run QA checks on a translated project.
    
    Args:
        project_id: Project to check
    
    Returns:
        QA report summary
    """
    db = get_db()
    
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return {"error": "Project not found"}
        
        # Get glossary
        glossary = db.query(GlossaryTerm).filter(
            GlossaryTerm.project_id == project_id
        ).all()
        glossary_list = [
            {
                "source_term": t.source_term,
                "target_term": t.target_term,
            }
            for t in glossary
        ]
        
        # Get all blocks
        blocks = db.query(Block).join(Chapter).filter(
            Chapter.project_id == project_id
        ).all()
        
        blocks_data = [
            {
                "id": b.id,
                "chapter_id": b.chapter_id,
                "source_text": b.source_text,
                "translated_text": b.translated_text,
                "block_type": b.block_type.value if hasattr(b.block_type, 'value') else b.block_type,
                "skip_translation": b.skip_translation,
            }
            for b in blocks
        ]
        
        # Run QA
        qa_engine = QAEngine()
        report = qa_engine.generate_report(
            project_id=project_id,
            blocks=blocks_data,
            glossary=glossary_list
        )
        
        return {
            "total_blocks": report.total_blocks,
            "checked_blocks": report.checked_blocks,
            "total_issues": report.total_issues,
            "issues_by_type": report.issues_by_type,
            "error_count": report.error_count,
            "warning_count": report.warning_count,
        }
        
    finally:
        db.close()
