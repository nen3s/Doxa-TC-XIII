# Seed & Dataset (`BE-B` & `AI-A`)

Placez les fichiers bruts PDF ou DOCX du dataset de test dans `seed/raw/` (**ignoré par Git** via `.gitignore` pour ne pas exposer de données candidats dans le dépôt).

L'ingestion en mode dry-run ne fait aucun appel réseau. Les pages sont conservées pour les PDF ; elles sont inconnues (`null`) pour les DOCX, car le format ne fournit pas de pagination fiable :

```powershell
python seed\ingest_chunks.py --input-dir seed\raw
```

L'upload réel exige un mapping complet (`cv_file`, `document_id` — UUID du document côté Backend, `application_id` et `offer_id` optionnels) et un JWT utilisateur dans `INGEST_JWT`. Les chunks d'un même document sont envoyés en un seul appel (le Backend remplace les chunks du document).

```powershell
python seed\ingest_chunks.py --send --input-dir seed\raw --mapping seed\mapping.csv
```

Après `python -m app.scripts.seed` (depuis `backend/`), les vecteurs sont factices et la recherche dans les CV ne trouve rien. Réindexez les documents avec un JWT DRH ou recruteur (présent dans `backend/seed_output.json`) :

```powershell
$env:INGEST_JWT = "<jwt>"
python seed\reindex_backend.py
```

Ce dossier versionné doit contenir uniquement :
- les scripts de mapping / import idempotent vers PostgreSQL (`BE-B`) ;
- les scripts d'ingestion / chunking vers `/api/v1/ai-tools/chunks/upsert` (`AI-A`) ;
- un fichier anonymisé d'exemple de comptes de démo (6 rôles) et disponibilités d'évaluateurs (sans mot de passe réel).
