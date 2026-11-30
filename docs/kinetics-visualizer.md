# Kinetics Visualizer

The **Kinetics Visualizer** provides an interactive view of action potential and afterhyperpolarization measurements on individual recordings.

Use it to inspect AP threshold/onset, peak, rise landmarks, half-height crossings, and AHP trough and related markers. Confirm that the selected AP and any AHP trough correspond to the intended biological event, especially when the waveform is noisy or the AHP does not fully recover.

The AHP search looks for the lowest post-AP voltage up to **40 ms after AP half-fall**, stopping sooner at the next AP, injection end, or capture boundary. Later minima do not count as AHP troughs.

For measurement conventions, see [Mathematical Methods](mathematical-methods.md).

AP selection uses the first 75% of the positive current step (peak timing). The final quarter is excluded from selection, not from recovery measurements. Set both injection bounds manually for voltage-only recordings; without usable current timing the full-sweep fallback remains available. Older reference captures cannot be retrospectively screened across their original sweeps.

AHP Return marks the first upward arrival at the midpoint between AHP onset and trough voltage after the trough. AHP duration is Return minus Onset; no crossing means an unresolved measurement.
