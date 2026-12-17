# Technical notes and known limitations

## Scheduling and wellbeing
- The scheduler constructs free time windows using existing scheduled tasks, fixed blocks and availability, then considers beginning, middle and end positions inside each free window.
- Candidate scoring allocates up to 30 points for time preference, 25 for productive hours, 20 for priority, 15 for mood/energy alignment and 10 for earlier placement. These are heuristic weights, not a learned optimizer.
- For a given task/date, the mood term is identical across candidate slots. It adjusts scores without necessarily changing their relative ordering. Low mood/energy reduces the score of harder tasks but does not prevent scheduling them. Sleep and stress are logged; neither is an input to the ML models or directly to the slot score.
- The scheduler picks morning/afternoon/evening alternatives where possible, rather than always returning the three globally highest scores. A preferred evening time does not guarantee an evening recommendation.
- The original code applies a 24-hour deadline buffer to candidate placement; this can reduce suggestions for urgent tasks. Not all settings are necessarily enforced as hard constraints. These policies are retained from the original application.

## Evaluation
The original artifacts were evaluated using the actual 8,000-row archived synthetic table, not a regenerated sample. The original seed and train/test splits were kept. The duration regression results are raw ensemble predictions (no runtime capping); priority uses raw predicted duration for the classifier's historical feature construction.
The training script originally contained fixed strings for four priority metrics; those were replaced with calculated values. The previous report/plot artifacts are not used as authoritative performance evidence. The reported accuracy is not a real-world clinical/productivity claim.

Duration targets have a substantial random sampling component, and the measured MAE is worse than both constant baselines. Priority labels are generated from importance, due-date and keyword rules with noise; the high score largely measures recovery of those rules.
A random example-level split may include related/repeated titles in both sets. The priority model uses predictions from a duration model fitted before the independently stratified priority split; this is not an independent end-to-end holdout. Future evaluation should use group or time-aware splits, out-of-fold stacking, and observed completion times.
Runtime inference rounds/caps duration in some UI pathways; runtime end-to-end metrics may differ.

## Privacy and security
SQLite is a local single-user database with no application authentication or tenant isolation. Do not expose it on a public/shared server as-is. The database, training datasets, full academic reports and caches are deliberately not bundled. The original page code uses HTML rendering and external stylesheet/font references; no security audit or visual redesign was performed. Treat joblib model files as executable on load and only use trusted copies.

## Reproducibility
Model artifacts were saved with scikit-learn 1.7.2. The original compressed duration payload is byte-for-byte identical after decompression. No model was retrained, quantized or converted. The exact archived synthetic CSV is needed to reproduce the figures.
