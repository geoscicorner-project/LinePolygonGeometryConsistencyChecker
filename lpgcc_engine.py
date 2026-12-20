# -*- coding: utf-8 -*-
"""Geometry checking engine for LPGCC."""
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsDistanceArea,
    QgsFeature, QgsFeatureRequest, QgsGeometry, QgsPointXY, QgsProject,
    QgsSpatialIndex, QgsVectorLayer, QgsWkbTypes
)
from qgis.PyQt.QtCore import QVariant
import math


class LPGCCError(Exception):
    pass


class LPGCCEngine:
    def __init__(self, line_layer, polygon_layer, line_crs, polygon_crs,
                 tolerance=0.001, check_outside=True, check_dangle=True,
                 feedback=None):
        self.line_layer = line_layer
        self.polygon_layer = polygon_layer
        self.line_crs = line_crs
        self.polygon_crs = polygon_crs
        self.tolerance = max(0.0, float(tolerance))
        self.check_outside = check_outside
        self.check_dangle = check_dangle
        self.feedback = feedback
        self.project = QgsProject.instance()
        self.work_crs = self._choose_work_crs()
        self._line_transform = self._make_transform(line_crs, self.work_crs)
        self._polygon_transform = self._make_transform(polygon_crs, self.work_crs)

    def _make_transform(self, source, target):
        if source == target:
            return None
        return QgsCoordinateTransform(source, target, self.project)

    def _choose_work_crs(self):
        # Use the common input CRS only when it is projected and measured in metres.
        if self.line_crs == self.polygon_crs and self.line_crs.isValid():
            if (self.line_crs.isGeographic() is False and
                    self.line_crs.mapUnits() ==  meters_unit()):
                return self.line_crs
        # Otherwise derive a UTM zone from the combined data extent in longitude/latitude.
        line_extent = self._extent_in_wgs84(self.line_layer, self.line_crs)
        poly_extent = self._extent_in_wgs84(self.polygon_layer, self.polygon_crs)
        if line_extent is None and poly_extent is None:
            raise LPGCCError('Unable to determine a valid extent for selecting the working CRS.')
        extents = [e for e in (line_extent, poly_extent) if e is not None]
        xmin = min(e[0] for e in extents); ymin = min(e[1] for e in extents)
        xmax = max(e[2] for e in extents); ymax = max(e[3] for e in extents)
        lon = (xmin + xmax) / 2.0
        lat = (ymin + ymax) / 2.0
        zone = max(1, min(60, int(math.floor((lon + 180.0) / 6.0)) + 1))
        epsg = (32600 if lat >= 0 else 32700) + zone
        crs = QgsCoordinateReferenceSystem('EPSG:%d' % epsg)
        if not crs.isValid():
            raise LPGCCError('Could not create the automatically selected UTM CRS.')
        return crs

    def _extent_in_wgs84(self, layer, source_crs):
        if not source_crs.isValid() or layer.featureCount() == 0:
            return None
        extent = layer.extent()
        if source_crs.authid() == 'EPSG:4326':
            return (extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum())
        tr = QgsCoordinateTransform(source_crs, QgsCoordinateReferenceSystem('EPSG:4326'), self.project)
        try:
            e = tr.transformBoundingBox(extent)
            return (e.xMinimum(), e.yMinimum(), e.xMaximum(), e.yMaximum())
        except Exception as exc:
            raise LPGCCError('Could not transform input extent to geographic coordinates: %s' % exc)

    def _copy_features(self, layer, transform, label):
        result = []
        total = layer.featureCount()
        for i, feature in enumerate(layer.getFeatures()):
            if self.feedback and self.feedback.wasCanceled():
                raise LPGCCError('Processing canceled.')
            geom = QgsGeometry(feature.geometry())
            if geom.isNull() or geom.isEmpty():
                continue
            if transform is not None:
                try:
                    geom.transform(transform)
                except Exception as exc:
                    raise LPGCCError('Failed to transform %s feature %s: %s' % (label, feature.id(), exc))
            result.append((feature.id(), geom))
            if self.feedback and total:
                self._set_progress(int((i + 1) * 20.0 / total))
        return result

    @staticmethod
    def _line_parts(geometry):
        if geometry.isMultipart():
            return [QgsGeometry.fromPolylineXY(part) for part in geometry.asMultiPolyline() if len(part) >= 2]
        points = geometry.asPolyline()
        return [QgsGeometry.fromPolylineXY(points)] if len(points) >= 2 else []

    def _connected_to_other_line(self, point_geom, source_line_id,
                                 line_index, line_geom_by_id):
        """Return True when a point touches any other line feature."""
        search_rect = point_geom.boundingBox()
        search_rect.grow(self.tolerance)
        for candidate_id in line_index.intersects(search_rect):
            if candidate_id == source_line_id:
                continue
            candidate_geom = line_geom_by_id.get(candidate_id)
            if (candidate_geom is not None and
                    point_geom.distance(candidate_geom) <= self.tolerance):
                return True
        return False

    def _has_intersection_pattern(self, candidate_endpoint, source_line_id,
                                  source_line_geom, polygon_geom,
                                  polygon_boundary, line_index,
                                  line_geom_by_id):
        """Check for an inside continuation ending at another line feature.

        The inside continuation must belong to the same source line feature,
        touch the outside candidate at one end, and have its opposite end
        inside the polygon (away from the polygon boundary) connected to a
        different line feature.
        """
        endpoint_geom = QgsGeometry.fromPointXY(candidate_endpoint)
        try:
            inside_geometry = source_line_geom.intersection(polygon_geom)
        except Exception:
            # A failed topology operation must not suppress a possible error.
            return False
        if inside_geometry.isNull() or inside_geometry.isEmpty():
            return False

        for inside_part in self._line_parts(inside_geometry):
            points = inside_part.asPolyline()
            if len(points) < 2:
                continue
            first_geom = QgsGeometry.fromPointXY(points[0])
            last_geom = QgsGeometry.fromPointXY(points[-1])

            if first_geom.distance(endpoint_geom) <= self.tolerance:
                opposite_geom = last_geom
            elif last_geom.distance(endpoint_geom) <= self.tolerance:
                opposite_geom = first_geom
            else:
                continue

            # The opposite end must be in the polygon interior, not another
            # boundary contact. This is the distinguishing intersection pattern.
            if not polygon_geom.contains(opposite_geom):
                continue
            if opposite_geom.distance(polygon_boundary) <= self.tolerance:
                continue

            if self._connected_to_other_line(
                    opposite_geom, source_line_id,
                    line_index, line_geom_by_id):
                return True
        return False

    @staticmethod
    def _polygon_boundary(geometry):
        """Return polygon rings as a line geometry.

        QgsGeometry does not expose a boundary() method in the QGIS API
        versions targeted by this plugin. Build the boundary explicitly
        from exterior and interior rings instead.
        """
        rings = []
        if geometry.isMultipart():
            polygons = geometry.asMultiPolygon()
            for polygon in polygons:
                for ring in polygon:
                    if len(ring) >= 2:
                        rings.append(ring)
        else:
            for ring in geometry.asPolygon():
                if len(ring) >= 2:
                    rings.append(ring)
        if not rings:
            return QgsGeometry()
        return QgsGeometry.fromMultiPolylineXY(rings)

    def run(self):
        line_features = self._copy_features(self.line_layer, self._line_transform, 'line')
        polygon_features = self._copy_features(self.polygon_layer, self._polygon_transform, 'polygon')
        if not line_features:
            raise LPGCCError('The line layer contains no usable geometries.')
        if not polygon_features:
            raise LPGCCError('The polygon layer contains no usable geometries.')

        outside_results = []
        dangle_results = []
        polygon_union = QgsGeometry.unaryUnion([g for _, g in polygon_features])
        polygon_boundaries = [(fid, geom, self._polygon_boundary(geom)) for fid, geom in polygon_features]

        if self.check_outside:
            # Reuse one spatial index for the intersection-exception filter.
            # The candidate connection must belong to a different line feature ID.
            outside_line_index = QgsSpatialIndex()
            outside_line_geom_by_id = {}
            for fid, geom in line_features:
                feature = QgsFeature()
                feature.setId(int(fid))
                feature.setGeometry(geom)
                outside_line_index.addFeature(feature)
                outside_line_geom_by_id[fid] = geom

            for line_fid, line_geom in line_features:
                outside = line_geom.difference(polygon_union)
                if outside.isNull() or outside.isEmpty():
                    continue
                for segment in self._line_parts(outside):
                    pts = segment.asPolyline()
                    if len(pts) < 2:
                        continue
                    start = QgsGeometry.fromPointXY(pts[0])
                    end = QgsGeometry.fromPointXY(pts[-1])
                    for poly_fid, poly_geom, boundary in polygon_boundaries:
                        if (start.distance(boundary) <= self.tolerance and
                                end.distance(boundary) <= self.tolerance):
                            # New exception: either end is sufficient. At that
                            # end, the same source feature must continue inside
                            # the polygon and meet a different line feature.
                            start_is_intersection = self._has_intersection_pattern(
                                pts[0], line_fid, line_geom, poly_geom, boundary,
                                outside_line_index, outside_line_geom_by_id)
                            end_is_intersection = self._has_intersection_pattern(
                                pts[-1], line_fid, line_geom, poly_geom, boundary,
                                outside_line_index, outside_line_geom_by_id)
                            if start_is_intersection or end_is_intersection:
                                break
                            outside_results.append((line_fid, poly_fid, segment, segment.length()))
                            break

        if self.check_dangle:
            # Spatial index of all line features; endpoint may connect to any other feature's
            # endpoint or interior vertex/segment. The same feature is excluded.
            line_index = QgsSpatialIndex()
            line_geom_by_id = {}
            for fid, geom in line_features:
                f = QgsFeature()
                f.setId(int(fid))
                f.setGeometry(geom)
                line_index.addFeature(f)
                line_geom_by_id[fid] = geom

            for line_fid, line_geom in line_features:
                for part in self._line_parts(line_geom):
                    points = part.asPolyline()
                    if len(points) < 2:
                        continue
                    for endpoint_name, point in (('START', points[0]), ('END', points[-1])):
                        point_geom = QgsGeometry.fromPointXY(point)
                        containing = []
                        for poly_fid, poly_geom, boundary in polygon_boundaries:
                            if poly_geom.contains(point_geom):
                                containing.append((poly_fid, boundary))
                        if not containing:
                            continue
                        # An endpoint on/near a polygon boundary is not a dangle under this rule.
                        if any(point_geom.distance(boundary) <= self.tolerance for _, boundary in containing):
                            continue
                        search_rect = point_geom.boundingBox()
                        search_rect.grow(self.tolerance)
                        candidate_ids = line_index.intersects(search_rect)
                        connected = False
                        for candidate_id in candidate_ids:
                            if candidate_id == line_fid:
                                continue
                            candidate_geom = line_geom_by_id.get(candidate_id)
                            if candidate_geom is not None and point_geom.distance(candidate_geom) <= self.tolerance:
                                connected = True
                                break
                        if not connected:
                            poly_fid = containing[0][0]
                            dangle_results.append((line_fid, poly_fid, point_geom, endpoint_name))

        if self.feedback:
            self._set_progress(80)
        outside_layer = self._make_output_layer('LPGCC_Outside_Reentry_Error', 'LineString', self.line_crs,
                                                [('line_id', QVariant.LongLong), ('polygon_id', QVariant.LongLong), ('length_m', QVariant.Double)])
        dangle_layer = self._make_output_layer('LPGCC_Dangle_Error', 'Point', self.line_crs,
                                               [('line_id', QVariant.LongLong), ('polygon_id', QVariant.LongLong), ('endpoint', QVariant.String)])
        self._write_outputs(outside_layer, outside_results, 'outside')
        self._write_outputs(dangle_layer, dangle_results, 'dangle')
        if self.feedback:
            self._set_progress(100)
        return outside_layer, dangle_layer, self.work_crs

    def _set_progress(self, value):
        if self.feedback is None:
            return
        if hasattr(self.feedback, 'setProgress'):
            self.feedback.setProgress(value)
        elif hasattr(self.feedback, 'setValue'):
            self.feedback.setValue(value)

    def _make_output_layer(self, name, geometry_type, crs, fields):
        layer = QgsVectorLayer(geometry_type, name, 'memory')
        layer.setCrs(crs)
        provider = layer.dataProvider()
        for field_name, field_type in fields:
            from qgis.core import QgsField
            provider.addAttributes([QgsField(field_name, field_type)])
        layer.updateFields()
        return layer

    def _write_outputs(self, layer, records, kind):
        provider = layer.dataProvider()
        features = []
        back_transform = self._make_transform(self.work_crs, self.line_crs)
        for record in records:
            f = QgsFeature(layer.fields())
            if kind == 'outside':
                line_id, polygon_id, geom, length = record
                if back_transform is not None:
                    geom = QgsGeometry(geom)
                    geom.transform(back_transform)
                f.setGeometry(geom)
                f.setAttributes([int(line_id), int(polygon_id), float(length)])
            else:
                line_id, polygon_id, geom, endpoint = record
                if back_transform is not None:
                    geom = QgsGeometry(geom)
                    geom.transform(back_transform)
                f.setGeometry(geom)
                f.setAttributes([int(line_id), int(polygon_id), endpoint])
            features.append(f)
        if features:
            provider.addFeatures(features)
            layer.updateExtents()


def meters_unit():
    # QgsUnitTypes.DistanceMeters without depending on enum spelling across QGIS releases.
    from qgis.core import QgsUnitTypes
    return QgsUnitTypes.DistanceMeters
