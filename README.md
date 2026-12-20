# Line-Polygon Geometry Consistency Checker (LPGCC)

A QGIS plugin for checking selected geometric consistency conditions between a line layer and a polygon layer. LPGCC currently provides **Outside-Reentry** and **Dangle** checks.

- **Plugin version:** 0.1.3
- **Author:** Suryanto
- **Contact:** geoscicorner@gmail.com
- **Minimum QGIS version:** 3.28
- **License:** GNU General Public License v2 or later (GPL-2.0-or-later)

## Features

### 1. Outside-Reentry check

The plugin subtracts the union of the input polygons from each input line using a geometric difference operation. The resulting outside portions are split into line parts. A part is considered an Outside-Reentry candidate when its two endpoints are within the configured tolerance of the boundary of the same polygon feature.

**Intersection exception (introduced in 0.1.3):** before a candidate is written to the output, LPGCC checks each of its endpoints. An endpoint qualifies for the exception when all of the following are true:

1. A continuation from the same source line feature exists inside the same polygon and touches the candidate endpoint.
2. The opposite endpoint of that inside continuation lies in the polygon interior and is not within the boundary tolerance.
3. That opposite endpoint connects, within the configured tolerance, to a different line feature ID.

If this complete pattern is found at **either endpoint** (logical OR), the outside candidate is excluded from the Outside-Reentry output. This is intended to avoid flagging certain legitimate road-intersection connections as errors. It does not change the original candidate-generation rule.

### 2. Dangle check

For each endpoint of each line part, LPGCC checks whether the point is inside a polygon. Endpoints outside polygons or within the configured tolerance of a polygon boundary are not reported. An interior endpoint is reported as a Dangle when it is not connected, within tolerance, to another line feature. A connection may be to any part of another line geometry, not only to one of its endpoints.

## Inputs and outputs

**Inputs**
- One line layer (LineString or MultiLineString).
- One polygon layer (Polygon or MultiPolygon).
- A tolerance value in metres (default: 0.001 m).
- Independent checkboxes for Outside-Reentry and Dangle.

**Outputs**
- `LPGCC_Outside_Reentry` — line features representing detected outside segments, with source line ID, polygon ID, and segment length in metres.
- `LPGCC_Dangle` — point features representing detected dangling endpoints, with source line ID, polygon ID, and endpoint label (`START` or `END`).

Results are added to the current QGIS project as temporary memory layers. The input layers are not modified, and LPGCC does not automatically repair geometries.

## CRS handling

- The plugin reads the CRS of each input layer. If a CRS is missing, the user is prompted to define it; the source layer is not modified.
- If both layers use the same projected CRS with metre map units, that CRS is used as the working CRS.
- Otherwise, LPGCC selects a UTM CRS from the centre of the combined input bounding extent in geographic coordinates.
- Processing is performed in the working CRS, and output geometries are transformed back to the line layer CRS.

## Installation

### From a ZIP package

1. Download `LinePolygonGeometryConsistencyChecker.zip` from the repository's Releases page (or use the prepared ZIP package).
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP file and install it.
4. Enable **Line-Polygon Geometry Consistency Checker** if it is not already enabled.

### Manual installation

Copy the plugin directory into the QGIS Python plugins directory. The directory must contain `metadata.txt`, `__init__.py`, `lpgcc.py`, `lpgcc_dialog.py`, `lpgcc_engine.py`, and `icon.svg`. Restart QGIS or reload plugins.

## Usage

1. Load the line and polygon layers into QGIS.
2. Launch **Line-Polygon Geometry Consistency Checker** from the toolbar or Plugins menu.
3. Select the line layer and polygon layer.
4. Set the tolerance in metres. The default is 0.001 m.
5. Enable one or both checks.
6. Run the validation.
7. Inspect the generated memory layers and their attributes.

## Important limitations and considerations

- Automatic UTM selection uses the centre of the combined bounding extent. For data spanning multiple UTM zones or very large regions, this may not be an appropriate single working CRS.
- The 0.001 m default tolerance is strict. Choose a value appropriate to source positional accuracy and coordinate precision.
- Multipart line parts are checked independently. Curved geometries should be converted to linear geometries before processing.
- The intersection exception is a geometric pattern heuristic. It may exclude a candidate when the described inside-continuation pattern is present; review results against the source data and intended topology rules.
- Results are temporary memory layers and should be exported if they need to be retained.
- LPGCC is a quality-control aid; it does not replace review of the source data or a complete topology validation workflow.

## Repository

[GitHub — geoscicorner-project/LinePolygonGeometryConsistencyChecker](https://github.com/geoscicorner-project/LinePolygonGeometryConsistencyChecker)

Please report bugs or feature requests through [GitHub Issues](https://github.com/geoscicorner-project/LinePolygonGeometryConsistencyChecker/issues).
