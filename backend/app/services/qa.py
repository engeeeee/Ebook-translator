"""QA Engine - quality assurance checks for translations."""
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class IssueSeverity(str, Enum):
    WARNING = "warning"
    ERROR = "error"


class IssueType(str, Enum):
    GLOSSARY_VIOLATION = "glossary_violation"
    UNTRANSLATED = "untranslated"
    MISSING_BLOCK = "missing_block"
    FORMAT_ERROR = "format_error"
    DUPLICATE = "duplicate"
    LENGTH_MISMATCH = "length_mismatch"


@dataclass
class QAIssue:
    """A single QA issue."""
    block_id: int
    chapter_id: int
    issue_type: IssueType
    severity: IssueSeverity
    description: str
    source_text: Optional[str] = None
    translated_text: Optional[str] = None
    suggestion: Optional[str] = None


@dataclass
class QAReport:
    """Complete QA report for a project."""
    project_id: int
    total_blocks: int
    checked_blocks: int
    issues: List[QAIssue] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.utcnow)
    
    @property
    def total_issues(self) -> int:
        return len(self.issues)
    
    @property
    def issues_by_type(self) -> Dict[str, int]:
        counts = {}
        for issue in self.issues:
            issue_type = issue.issue_type.value
            counts[issue_type] = counts.get(issue_type, 0) + 1
        return counts
    
    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.ERROR)
    
    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.WARNING)


class QAEngine:
    """Quality assurance engine for translation checking."""
    
    def __init__(self, chinese_threshold: float = 0.1):
        """
        Initialize QA engine.
        
        Args:
            chinese_threshold: Max ratio of Chinese chars allowed
        """
        self.chinese_threshold = chinese_threshold
    
    def check_block(
        self,
        block_id: int,
        chapter_id: int,
        source_text: str,
        translated_text: str,
        glossary: List[Dict[str, Any]] = None,
        block_type: str = "paragraph"
    ) -> List[QAIssue]:
        """
        Run all QA checks on a single block.
        
        Args:
            block_id: Block identifier
            chapter_id: Chapter identifier
            source_text: Original text
            translated_text: Translated text
            glossary: Glossary terms to check
            block_type: Type of block
        
        Returns:
            List of QA issues found
        """
        issues = []
        
        # Check for untranslated content
        untrans_issue = self.check_untranslated(
            block_id, chapter_id, translated_text
        )
        if untrans_issue:
            issues.append(untrans_issue)
        
        # Check glossary compliance
        if glossary:
            glossary_issues = self.check_glossary_compliance(
                block_id, chapter_id, source_text, translated_text, glossary
            )
            issues.extend(glossary_issues)
        
        # Check for format issues
        format_issues = self.check_format(
            block_id, chapter_id, source_text, translated_text, block_type
        )
        issues.extend(format_issues)
        
        # Check length ratio
        length_issue = self.check_length_ratio(
            block_id, chapter_id, source_text, translated_text
        )
        if length_issue:
            issues.append(length_issue)
        
        return issues
    
    def check_untranslated(
        self,
        block_id: int,
        chapter_id: int,
        translated_text: str
    ) -> Optional[QAIssue]:
        """Check if translation contains too much Chinese text."""
        if not translated_text:
            return QAIssue(
                block_id=block_id,
                chapter_id=chapter_id,
                issue_type=IssueType.UNTRANSLATED,
                severity=IssueSeverity.ERROR,
                description="Block has no translation",
                translated_text=translated_text
            )
        
        # Count Chinese characters
        chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", translated_text))
        total_chars = len(translated_text)
        
        if total_chars == 0:
            return None
        
        ratio = chinese_chars / total_chars
        
        if ratio > self.chinese_threshold:
            return QAIssue(
                block_id=block_id,
                chapter_id=chapter_id,
                issue_type=IssueType.UNTRANSLATED,
                severity=IssueSeverity.ERROR,
                description=f"Translation contains {ratio:.1%} Chinese characters",
                translated_text=translated_text[:200],
                suggestion="Re-translate this block"
            )
        
        return None
    
    def check_glossary_compliance(
        self,
        block_id: int,
        chapter_id: int,
        source_text: str,
        translated_text: str,
        glossary: List[Dict[str, Any]]
    ) -> List[QAIssue]:
        """Check if glossary terms are used correctly."""
        issues = []
        
        for term in glossary:
            source = term["source_term"]
            target = term["target_term"]
            
            # Check if source term appears in original
            if source in source_text:
                # Source term should NOT appear in translation
                if source in translated_text:
                    issues.append(QAIssue(
                        block_id=block_id,
                        chapter_id=chapter_id,
                        issue_type=IssueType.GLOSSARY_VIOLATION,
                        severity=IssueSeverity.ERROR,
                        description=f"Glossary term '{source}' was not translated",
                        source_text=source,
                        translated_text=translated_text[:200],
                        suggestion=f"Replace '{source}' with '{target}'"
                    ))
                # Target term SHOULD appear in translation
                elif target.lower() not in translated_text.lower():
                    issues.append(QAIssue(
                        block_id=block_id,
                        chapter_id=chapter_id,
                        issue_type=IssueType.GLOSSARY_VIOLATION,
                        severity=IssueSeverity.WARNING,
                        description=f"Expected glossary term '{target}' not found",
                        source_text=source,
                        translated_text=translated_text[:200],
                        suggestion=f"Ensure '{source}' is translated as '{target}'"
                    ))
        
        return issues
    
    def check_format(
        self,
        block_id: int,
        chapter_id: int,
        source_text: str,
        translated_text: str,
        block_type: str
    ) -> List[QAIssue]:
        """Check for format preservation issues."""
        issues = []
        
        if block_type == "list":
            # Check list structure preserved
            source_items = len(re.findall(r"^[-*•]\s", source_text, re.MULTILINE))
            target_items = len(re.findall(r"^[-*•]\s", translated_text, re.MULTILINE))
            
            # Also count numbered items
            source_items += len(re.findall(r"^\d+[.)]", source_text, re.MULTILINE))
            target_items += len(re.findall(r"^\d+[.)]", translated_text, re.MULTILINE))
            
            if source_items > 0 and target_items == 0:
                issues.append(QAIssue(
                    block_id=block_id,
                    chapter_id=chapter_id,
                    issue_type=IssueType.FORMAT_ERROR,
                    severity=IssueSeverity.WARNING,
                    description="List formatting may have been lost",
                    source_text=source_text[:100],
                    translated_text=translated_text[:100]
                ))
        
        elif block_type == "heading":
            # Check heading markers preserved
            if source_text.startswith("#") and not translated_text.startswith("#"):
                issues.append(QAIssue(
                    block_id=block_id,
                    chapter_id=chapter_id,
                    issue_type=IssueType.FORMAT_ERROR,
                    severity=IssueSeverity.WARNING,
                    description="Heading marker '#' was removed",
                    source_text=source_text,
                    translated_text=translated_text
                ))
        
        return issues
    
    def check_length_ratio(
        self,
        block_id: int,
        chapter_id: int,
        source_text: str,
        translated_text: str,
        min_ratio: float = 0.3,
        max_ratio: float = 3.0
    ) -> Optional[QAIssue]:
        """
        Check if translation length is reasonable.
        
        Chinese text typically becomes longer in English, but extreme
        ratios may indicate problems.
        """
        if not source_text or not translated_text:
            return None
        
        source_len = len(source_text)
        target_len = len(translated_text)
        ratio = target_len / source_len
        
        if ratio < min_ratio:
            return QAIssue(
                block_id=block_id,
                chapter_id=chapter_id,
                issue_type=IssueType.LENGTH_MISMATCH,
                severity=IssueSeverity.WARNING,
                description=f"Translation is very short ({ratio:.1%} of original)",
                source_text=source_text[:100],
                translated_text=translated_text[:100],
                suggestion="Check if content was omitted"
            )
        
        if ratio > max_ratio:
            return QAIssue(
                block_id=block_id,
                chapter_id=chapter_id,
                issue_type=IssueType.LENGTH_MISMATCH,
                severity=IssueSeverity.WARNING,
                description=f"Translation is very long ({ratio:.1%} of original)",
                source_text=source_text[:100],
                translated_text=translated_text[:100],
                suggestion="Check if content was added or repeated"
            )
        
        return None
    
    def check_duplicates(
        self,
        blocks: List[Dict[str, Any]]
    ) -> List[QAIssue]:
        """Check for suspicious duplicate translations."""
        issues = []
        
        # Group by translated text
        translations = {}
        for block in blocks:
            if block.get("translated_text"):
                text = block["translated_text"].strip()
                if len(text) > 50:  # Only check substantial blocks
                    if text not in translations:
                        translations[text] = []
                    translations[text].append(block)
        
        # Report duplicates
        for text, dupes in translations.items():
            if len(dupes) > 1:
                for block in dupes[1:]:
                    issues.append(QAIssue(
                        block_id=block["id"],
                        chapter_id=block["chapter_id"],
                        issue_type=IssueType.DUPLICATE,
                        severity=IssueSeverity.WARNING,
                        description=f"Identical translation found in {len(dupes)} blocks",
                        translated_text=text[:100]
                    ))
        
        return issues
    
    def generate_report(
        self,
        project_id: int,
        blocks: List[Dict[str, Any]],
        glossary: List[Dict[str, Any]] = None
    ) -> QAReport:
        """
        Generate a complete QA report for a project.
        
        Args:
            project_id: Project identifier
            blocks: List of block dicts with source/translated text
            glossary: Glossary terms
        
        Returns:
            Complete QA report
        """
        report = QAReport(
            project_id=project_id,
            total_blocks=len(blocks),
            checked_blocks=0
        )
        
        # Check each block
        for block in blocks:
            if block.get("skip_translation"):
                continue
            
            issues = self.check_block(
                block_id=block["id"],
                chapter_id=block["chapter_id"],
                source_text=block.get("source_text", ""),
                translated_text=block.get("translated_text", ""),
                glossary=glossary,
                block_type=block.get("block_type", "paragraph")
            )
            
            report.issues.extend(issues)
            report.checked_blocks += 1
        
        # Check for duplicates across all blocks
        duplicate_issues = self.check_duplicates(blocks)
        report.issues.extend(duplicate_issues)
        
        return report
