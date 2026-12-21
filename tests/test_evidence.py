from ai.app.agents.evidence import build_citations, assess


def test_short_training_is_not_treated_as_professional_experience():
    strength, warning = assess(
        "EXPERIENCE",
        "Bootcamp de Power BI pendant 2 jours",
    )
    assert strength == "WEAK"
    assert warning is not None


def test_citations_prioritize_experience_and_warn_on_training():
    citations = build_citations(
        [
            {
                "document_id": "doc-training",
                "application_id": "app-1",
                "filename": "CV-1.pdf",
                "section": "EDUCATION_TRAINING",
                "text": "Formation de Power BI pendant 2 jours.",
            },
            {
                "document_id": "doc-experience",
                "application_id": "app-2",
                "filename": "CV-2.pdf",
                "section": "EXPERIENCE",
                "text": "Power BI utilisé pour des tableaux de bord en banque.",
            },
        ],
        term="Power BI",
    )

    assert citations[0].document_id == "doc-experience"
    assert citations[0].warning is None
    assert citations[1].warning is not None
