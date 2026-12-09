## Investigation notes (written by hand after the runs)

- **Canada fails on `gap_behind` because of two rows.** OpenF1 has no `lap_duration` for Pérez's lap 52, his
  last lap before retiring, and no lap 53, so his lap end time is unknown. FastF1 has it. On laps 52 and 53
  Magnussen therefore has no car close behind him in the OpenF1 data (gap 135 s and 163 s instead of 14 s and
  3 s). Without these 2 rows out of 1,145, the correlation is 0.9998. This is missing source data, not a
  conversion error; the threshold was not changed and the race is reported as failed.
- **A conversion error was found and fixed during this work.** In the 2024 Canada session, OpenF1 starts each
  new stint on the pit in-lap instead of the out-lap (Bahrain and Saudi Arabia use the out-lap). On the first
  run every stint after the first was one lap older than in FastF1 (`tyre_age` MAE 0.58). The adapter now
  moves such stints to the out-lap; `tyre_age` then matches FastF1 exactly. The thresholds were not changed.
- Lap 1 has no lap time in FastF1 (standing start). The adapter leaves it empty too; before that, the
  previous-3-laps pace delta only had a 0.83 correlation on Bahrain.
- OpenF1 has a few extra rows (1 in Saudi Arabia, 3 in Canada) that the FastF1 dataset does not have; they
  are not compared.

**What this means.** For past races, OpenF1 reproduces the pit features and the model scores closely
(Spearman between the two probability series 0.987 to 0.997, alert agreement above 99 %). It can still miss a
lap end time when a car retires, which shifts the gap of the car ahead of it. Live use is not validated.
