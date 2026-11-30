# Bulk Kinetics

**Bulk Kinetics** processes a collection of rheobase recordings and selects the first AP from the first AP-generating sweep of each recording.

After processing, download one of two concise kinetics exports:

- **Absolute kinetics CSV:** event landmarks use the recording sweep's time coordinates (ms).
- **Relative kinetics CSV:** landmark timestamps are expressed relative to the AP peak, so the AP peak is at 0 ms.

Each export contains the original 16 fields plus **AP peak Vm (mV)** and **AHP trough Vm (mV)**. These two fields are the directly sampled, absolute membrane voltages; unlike the landmark timestamps, they are **identical in both exports**. AP amplitude remains peak minus AP threshold, and AHP amplitude remains the positive depth from AP threshold to the trough. Older 16-column CSVs are still importable, with unavailable absolute voltages left blank.

The AHP trough search defaults to **40 ms after AP half-fall** (also the maximum), matching Kinetics Visualizer. Bulk Kinetics allows a shorter cutoff, down to 1 ms. The search can stop earlier at the next AP or a recording/capture boundary; bulk can optionally include post-injection samples. Inspect late troughs for slow drift.

Time *durations*, including rise times and half-width, are unchanged between exports. Both exports include identifiers and electrophysiological measurements. Unresolved measurements are left empty rather than inferred.

The bulk workflow also reports processing status to help identify recordings requiring manual review.


## Optional group assignment (2–6 groups)

Enable **Assign groups during upload** and select the number of groups (2 through 6). Each group gets its own ABF/AXGD/AXGX upload box. Absolute and AP-peak-relative CSV exports then include a **Group** column with zero-based IDs (`0`–`5`). Without this option, the exports contain 18 columns (the original 16 plus the two membrane voltages). Open Compare Groups to use the preassigned recordings automatically.

## Average resting membrane potential and voltage baselines

**Average RMP (mV)** is calculated by averaging voltage samples strictly **before current-injection onset in each sweep**, then giving each qualifying sweep equal weight in a recording-wide mean. Onset is derived from the current-command/current-monitor trace. A sweep without an identifiable step (including a zero-current sweep) can use the median step onset from other sweeps; the manually specified injection start overrides these values. If neither identifiable step nor manual start is available, RMP remains blank instead of being inferred from arbitrary samples. **RMP sweeps used** reports the number of qualifying sweeps.

**AP onset Vm (mV)** is the raw voltage at the configured dV/dt threshold. It is distinct from average RMP. Existing AP amplitude is AP peak minus AP onset Vm; positive AHP amplitude is AP onset Vm minus AHP trough Vm. New RMP-relative values are **signed**: AP peak minus average RMP and AHP trough minus average RMP. These values are unchanged between absolute and relative timestamp exports.

Previously generated CSVs remain readable for available measures, but missing pre-injection RMP cannot be reconstructed from scalar kinetics. Reprocess raw recordings to populate all eight comparison panels.

### Injection-relative AP eligibility

Only AP peaks in the first 75% of the positive current step are eligible. The first qualifying sweep in recording order contributes its first eligible AP. The cutoff does not shorten the AHP recovery window. With no usable current trace, set both injection bounds manually; otherwise the legacy full-sweep fallback applies. A known current trace with no positive step is excluded unless manually overridden. Reprocess previous exports to apply the new selection rule.

AHP duration is the elapsed time from AHP onset to the first upward arrival at the midpoint between onset and trough voltage after a resolved trough, within the recovery capture and before injection cessation or the next AP. Unresolved durations are blank; AHP duration assessed distinguishes newly analyzed recordings from legacy CSVs. The AHP duration recovery (%) column identifies the 50% definition; older full-recovery durations are ignored on import. Reprocess original recordings.
