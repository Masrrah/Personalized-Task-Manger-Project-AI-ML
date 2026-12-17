# Original fitted model artifacts

The original 113,150,365-byte duration model exceeds the standard 100 MiB Git limit. XZ compression preserves every byte, and the compressed stream is split into two smaller files to support GitHub browser upload's 25 MiB per-file limit. Keep both files together in this folder; the application loads them automatically with joblib.
The separate priority artifact is identical to the original.

Do not rename the model parts or upload a partial set. No extraction step is needed. Only load trusted model files.
The original uncompressed SHA-256 values are documented in [release notes](../docs/RELEASE_NOTES.md).
