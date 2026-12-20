# -*- coding: utf-8 -*-
import os
from qgis.PyQt.QtWidgets import QMessageBox, QProgressDialog
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.PyQt.QtCore import Qt
from qgis.core import QgsWkbTypes, QgsProject
from .lpgcc_dialog import LPGCCDialog
from .lpgcc_engine import LPGCCEngine, LPGCCError


class LPGCCPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), 'icon.svg')
        self.action = QAction(QIcon(icon_path), 'Line-Polygon Geometry Consistency Checker', self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu('&LPGCC', self.action)

    def unload(self):
        if self.action:
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginMenu('&LPGCC', self.action)

    def run(self):
        self.dialog = LPGCCDialog(self.iface.mainWindow())
        self.dialog.run_button.clicked.connect(self._run_check)
        self.dialog.show()

    def _run_check(self):
        line_layer, polygon_layer = self.dialog.selected_layers()
        if line_layer is None or polygon_layer is None:
            QMessageBox.warning(self.dialog, 'Input required', 'Select both a line layer and a polygon layer.')
            return
        if line_layer.id() == polygon_layer.id():
            QMessageBox.warning(self.dialog, 'Invalid input', 'The line and polygon layers must be different.')
            return
        if QgsWkbTypes.geometryType(line_layer.wkbType()) != QgsWkbTypes.LineGeometry:
            QMessageBox.warning(self.dialog, 'Invalid geometry', 'The selected line layer is not a line layer.')
            return
        if QgsWkbTypes.geometryType(polygon_layer.wkbType()) != QgsWkbTypes.PolygonGeometry:
            QMessageBox.warning(self.dialog, 'Invalid geometry', 'The selected polygon layer is not a polygon layer.')
            return
        if not self.dialog.outside_check.isChecked() and not self.dialog.dangle_check.isChecked():
            QMessageBox.warning(self.dialog, 'No checks selected', 'Enable at least one validation check.')
            return

        line_crs = self.dialog.resolve_crs(line_layer, 'Line layer')
        if line_crs is None:
            return
        polygon_crs = self.dialog.resolve_crs(polygon_layer, 'Polygon layer')
        if polygon_crs is None:
            return

        self.dialog.run_button.setEnabled(False)
        progress = QProgressDialog('Checking geometries...', 'Cancel', 0, 100, self.dialog)
        progress.setWindowModality(Qt.WindowModal)
        progress.show()
        try:
            engine = LPGCCEngine(
                line_layer, polygon_layer, line_crs, polygon_crs,
                tolerance=self.dialog.tolerance_spin.value(),
                check_outside=self.dialog.outside_check.isChecked(),
                check_dangle=self.dialog.dangle_check.isChecked(),
                feedback=progress)
            outside_layer, dangle_layer, work_crs = engine.run()
            project = QgsProject.instance()
            if self.dialog.outside_check.isChecked():
                project.addMapLayer(outside_layer)
            if self.dialog.dangle_check.isChecked():
                project.addMapLayer(dangle_layer)
            QMessageBox.information(self.dialog, 'LPGCC completed',
                'Validation completed.\n\nWorking CRS: %s\nOutside-Reentry errors: %d\nDangle errors: %d\n\nResults were added as temporary memory layers.' %
                (work_crs.authid(), outside_layer.featureCount(), dangle_layer.featureCount()))
        except LPGCCError as exc:
            QMessageBox.critical(self.dialog, 'LPGCC error', str(exc))
        except Exception as exc:
            QMessageBox.critical(self.dialog, 'Unexpected error', 'The validation could not be completed:\n%s' % exc)
        finally:
            progress.close()
            self.dialog.run_button.setEnabled(True)
