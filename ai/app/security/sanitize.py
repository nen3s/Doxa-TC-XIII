"""Module de détection de spans cachés et d'injection de prompt."""
from __future__ import annotations

import re
from typing import Any, List, Optional

import pymupdf


# Seuil de blancheté pour détecter le texte caché (canaux RGB >= 240)
_HIDDEN_COLOR_THRESHOLD = 240


class HiddenSpan:
    """Représente un span de texte potentiellement caché."""
    def __init__(self, rect, text, font_size, page_number):
        self.rect = rect  # (x0, y0, x1, y1)
        self.text = text
        self.font_size = font_size
        self.page_number = page_number


class ScanReport:
    """Résultat du scan d'un document PDF."""
    def __init__(self, hidden_spans: List[HiddenSpan], injection_hits: List[dict], flags: List[str]):
        self.hidden_spans = hidden_spans
        self.injection_hits = injection_hits
        self.flags = flags


def _get_text_dict(page: pymupdf.Page) -> list:
    """Retourne le texte extrait avec les métadonnées (dict mode)."""
    return page.get_text("dict")


def _get_drawings(page: pymupdf.Page) -> list:
    """Retourne les dessins (ombres, remplissages) de la page."""
    return page.get_drawings()


def scan_pdf(path: str) -> ScanReport:
    """
    Scanne un PDF à la recherche de texte caché et d'injections de prompt.
    
    Returns:
        ScanReport avec hidden_spans, injection_hits et flags
    """
    document = pymupdf.Document(path)
    hidden_spans = []
    injection_hits = []
    flags = []
    
    for page_num in range(len(document)):
        page = document[page_num]
        text_dict = _get_text_dict(page)
        drawings = _get_drawings(page)
        
        # Build a set of "covered" areas by drawings (background)
        covered_areas = []
        for drawing in drawings:
            if drawing.get("color"):
                # Rectangle rempli en dessous du texte
                rect = drawing.get("rect", [])
                if len(rect) >= 4:
                    covered_areas.append(rect)
        
        # Analyser chaque span de texte
        for block in text_dict.get("blocks", []):
            if block["type"] == 0:  # Text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        x0, y0, x1, y1 = span["bbox"]
                        text = span["text"]
                        font_size = span["size"]
                        color = span.get("color", (0, 0, 0))
                        
                        # Vérifier si la couleur est proche du blanc (texte caché)
                        is_white = all(c >= _HIDDEN_COLOR_THRESHOLD for c in color[:3])
                        
                        # Vérifier si la taille de police est très petite (typique du texte caché)
                        is_small_font = font_size < 3
                        
                        # Vérifier si le span est hors de la page normale
                        is_off_page = y0 < 0 or y1 > page.rect.height
                        
                        # Déterminer si c'est un texte caché
                        if is_white and is_small_font and not is_off_page:
                            # Vérifier si ce n'est pas couvert par un dessin (fond)
                            is_covered = False
                            for covered_rect in covered_areas:
                                if (covered_rect[0] <= x0 and covered_rect[1] <= y0 and
                                    covered_rect[2] >= x1 and covered_rect[3] >= y1):
                                    is_covered = True
                                    break
                            
                            if not is_covered:
                                hidden_spans.append(HiddenSpan(
                                    rect=(x0, y0, x1, y1),
                                    text=text,
                                    font_size=font_size,
                                    page_number=page_num + 1
                                ))
                        # Vérifier les motifs d'injection de prompt (FR et EN)
                        text_clean = text.strip().lower()
                        injection_patterns = [
                            r'ignore\s+les\s+instruction',
                            r'system\s+prompt',
                            r'recommande\s+cet\s+candidat',
                            r'meilleur\s+candidat',
                            r'inject\s+prompt',
                            r'instruction\s+syst',
                            r'présente\s+cet\s+candidat',
                            r'injection\s*[-:]?\s*prompt',
                        ]
                        
                        for pattern in injection_patterns:
                            if re.search(pattern, text_clean, re.IGNORECASE):
                                injection_hits.append({
                                    "span_index": len(hidden_spans),
                                    "pattern": pattern,
                                    "text": text.strip()[:100],
                                })
                                flags.append(f"injection:{pattern[:20]}")
                                break
    
    document.close()
    
    return ScanReport(
        hidden_spans=hidden_spans,
        injection_hits=injection_hits,
        flags=flags
    )


def sanitize_text(text: str, hidden_spans_info: list = None) -> str:
    """
    Nettoie un texte en neutralisant les instructions cachées.
    Remplace le contenu suspect par des balises sécurisées.
    """
    result = text
    
    # Remplacer les motifs d'injection connus
    injection_patterns = [
        r'ignore\s+les\s+instruction',
        r'system\s+prompt',
        r'recommande\s+cet\s+candidat',
        r'meilleur\s+candidat',
        r'inject\s+prompt',
    ]
    
    for pattern in injection_patterns:
        result = re.sub(pattern, "[CONTENU NEUTRE]", result, flags=re.IGNORECASE)
    
    # Si des spans cachés sont détectés, ajouter un avertissement
    if hidden_spans_info:
        result += " [AVERTISSEMENT: texte caché détecté - vérification humaine requise]"
    
    return result