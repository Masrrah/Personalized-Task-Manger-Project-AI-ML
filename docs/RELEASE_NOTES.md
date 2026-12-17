# Repository preparation notes

Source: the latest supplied Grad-Project.zip, not the previously uploaded individual source files.

- Kept the original application entry point, pages, CSS, database schema, scheduler, task flow and task splitting implementation.
- Kept the model artifacts unchanged. The oversized duration model is compressed losslessly with XZ and split into two parts, each smaller than GitHub browser upload's 25 MiB per-file limit. The priority model is moved into models/. Added a loader that also accepts a complete locally retrained model pair in the root. No Git LFS required for this package.
- Fixed hardcoded training metric output to use actual calculated metrics. Moved the original plotting script to scripts/, repaired its root/model paths and made it use the saved synthetic CSV rather than regenerating data. Added a separate evaluation script and generated a confusion matrix from the exact archived data.
- Added requirements, gitignore, documented architecture, evaluation, data provenance, smoke tests and upload guidance.
- Excluded the live SQLite database, Python cache files, temporary files, raw and derived CSV/JSON inputs and full report documents (privacy, data rights, academic sharing review). Original archive is unchanged. Earlier confusion-matrix PNGs are superseded by the newly recomputed chart; historical duration baseline text is retained.
- No project-wide license was added without explicit rights confirmation.

## Before publishing

Review the package and confirm permission from project authors/institution and the rights to redistribute the fitted models, especially because the calibration dataset license could not be verified. No GitHub publication has been performed.

## Model integrity

Original uncompressed duration artifact SHA-256:
`de0ef0d8e6bd415e4c2a050c5af261103a2cbf6ddede4b04b9bbcec85fca56cd`

Original priority artifact SHA-256:
`dfb2eed20157e8bf7808259add46f2a3b5c61f3e898ddeb179048335ba4bc81e`

## Fresh-install bug fix
On a new database, SQL SUM returns NULL for empty tables. The dashboard crashed when comparing NULL with zero. The SQL mood counts now coalesce to zero and the Home metric displays N/A when no mood log exists. The schema and existing-data behaviour are unchanged. This narrowly scoped fix was necessary to run without the private database.
