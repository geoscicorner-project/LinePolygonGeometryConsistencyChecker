# Changelog

## [0.1.3] - 2026-12-20
- Added an Outside-Reentry intersection exception based on an inside continuation from the same source line feature.
- The exception requires the continuation's opposite endpoint to be inside the same polygon and connected to a different line feature ID.
- The exception is applied when the pattern is found at either endpoint of an outside candidate.
- Reuses a spatial index for candidate line-connection searches.

## [0.1.2]
- Fixed polygon boundary extraction by constructing boundary linework from exterior and interior rings.

## [0.1.1]
- Fixed cancellation checks by using `QProgressDialog.wasCanceled()`.

## [0.1.0]
- Initial prototype with Outside-Reentry and Dangle checks.
- Added automatic working CRS selection and temporary memory outputs.
