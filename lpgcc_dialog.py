# -*- coding: utf-8 -*-
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QDoubleSpinBox, QCheckBox, QPushButton, QMessageBox, QGroupBox)
from qgis.core import QgsProject, QgsMapLayerType, QgsWkbTypes
from qgis.gui import QgsProjectionSelectionDialog


class LPGCCDialog(QDialog):
    def __init__(self, parent=None):
        super(LPGCCDialog, self).__init__(parent)
        self.setWindowTitle('Line-Polygon Geometry Consistency Checker')
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)

        group = QGroupBox('Input layers')
        form = QVBoxLayout(group)
        form.addWidget(QLabel('Line layer:'))
        self.line_combo = QComboBox()
        form.addWidget(self.line_combo)
        form.addWidget(QLabel('Polygon layer:'))
        self.polygon_combo = QComboBox()
        form.addWidget(self.polygon_combo)
        layout.addWidget(group)

        group = QGroupBox('Validation options')
        opts = QVBoxLayout(group)
        self.outside_check = QCheckBox('Check Outside-Reentry Error')
        self.outside_check.setChecked(True)
        self.dangle_check = QCheckBox('Check Dangle Error')
        self.dangle_check.setChecked(True)
        opts.addWidget(self.outside_check)
        opts.addWidget(self.dangle_check)
        row = QHBoxLayout()
        row.addWidget(QLabel('Tolerance (metres):'))
        self.tolerance_spin = QDoubleSpinBox()
        self.tolerance_spin.setDecimals(6)
        self.tolerance_spin.setRange(0.000001, 1000.0)
        self.tolerance_spin.setSingleStep(0.001)
        self.tolerance_spin.setValue(0.001)
        row.addWidget(self.tolerance_spin)
        opts.addLayout(row)
        layout.addWidget(group)

        buttons = QHBoxLayout()
        self.run_button = QPushButton('Run Check')
        self.close_button = QPushButton('Close')
        buttons.addStretch(1)
        buttons.addWidget(self.run_button)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self.close_button.clicked.connect(self.reject)
        self._populate_layers()

    def _populate_layers(self):
        self.line_combo.clear()
        self.polygon_combo.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if layer.type() != QgsMapLayerType.VectorLayer:
                continue
            geometry_type = QgsWkbTypes.geometryType(layer.wkbType())
            item = (layer.name(), layer.id())
            if geometry_type == QgsWkbTypes.LineGeometry:
                self.line_combo.addItem(*item)
            elif geometry_type == QgsWkbTypes.PolygonGeometry:
                self.polygon_combo.addItem(*item)

    def selected_layers(self):
        project = QgsProject.instance()
        return project.mapLayer(self.line_combo.currentData()), project.mapLayer(self.polygon_combo.currentData())

    def resolve_crs(self, layer, label):
        crs = layer.crs()
        if crs.isValid():
            return crs
        QMessageBox.warning(self, 'Undefined CRS',
            'The CRS of layer "%s" is undefined. Please select the CRS that correctly describes its coordinates.' % label)
        selector = QgsProjectionSelectionDialog(self)
        selector.setWindowTitle('Define CRS - %s' % label)
        if selector.exec_():
            selected = selector.crs()
            if selected.isValid():
                return selected
        return None
