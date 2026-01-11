"""
PyQt6 GUI for the Realistic Shadow Generator.
"""

import sys
import os
import cv2
import numpy as np
from pathlib import Path
from typing import Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QFileDialog, QGroupBox, QScrollArea,
    QSplitter, QStatusBar, QProgressBar, QMessageBox, QSpinBox, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QImage, QPixmap, QFont, QPalette, QColor

from .core import (
    LightSettings, ShadowSettings, extract_subject_mask,
    generate_shadow, composite_image
)


class ProcessingThread(QThread):
    """Background thread for heavy processing."""
    finished = pyqtSignal(object)
    progress = pyqtSignal(str)
    error = pyqtSignal(str)
    
    def __init__(self, task: str, **kwargs):
        super().__init__()
        self.task = task
        self.kwargs = kwargs
    
    def run(self):
        try:
            if self.task == "extract_mask":
                self.progress.emit("Extracting subject...")
                mask = extract_subject_mask(self.kwargs['image'])
                self.finished.emit(('mask', mask))
            
            elif self.task == "generate_shadow":
                self.progress.emit("Generating shadow...")
                shadow, contact = generate_shadow(
                    self.kwargs['mask'],
                    self.kwargs['light'],
                    self.kwargs['settings'],
                    self.kwargs.get('depth_map')
                )
                self.finished.emit(('shadow', shadow, contact))
            
            elif self.task == "composite":
                self.progress.emit("Compositing...")
                result = composite_image(
                    self.kwargs['foreground'],
                    self.kwargs['background'],
                    self.kwargs['mask'],
                    self.kwargs['shadow'],
                    self.kwargs['position']
                )
                self.finished.emit(('composite', result))
                
        except Exception as e:
            self.error.emit(str(e))


def numpy_to_qpixmap(image: np.ndarray, max_size: int = 600) -> QPixmap:
    """Convert numpy array to QPixmap with scaling."""
    if len(image.shape) == 2:
        # Grayscale
        h, w = image.shape
        img_uint8 = image.astype(np.uint8)
        qimg = QImage(img_uint8.data, w, h, w, QImage.Format.Format_Grayscale8)
    elif image.shape[2] == 3:
        # BGR
        h, w, c = image.shape
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        qimg = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888)
    else:
        # BGRA
        h, w, c = image.shape
        rgba = cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA)
        qimg = QImage(rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
    
    pixmap = QPixmap.fromImage(qimg.copy())
    
    # Scale if needed
    if pixmap.width() > max_size or pixmap.height() > max_size:
        pixmap = pixmap.scaled(
            max_size, max_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
    
    return pixmap


class ShadowGeneratorGUI(QMainWindow):
    """Main GUI window for the Shadow Generator."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🌑 Realistic Shadow Generator")
        self.setMinimumSize(1400, 900)
        
        # Data storage
        self.foreground_image: Optional[np.ndarray] = None
        self.background_image: Optional[np.ndarray] = None
        self.depth_map: Optional[np.ndarray] = None
        self.subject_mask: Optional[np.ndarray] = None
        self.shadow_image: Optional[np.ndarray] = None
        self.composite_result: Optional[np.ndarray] = None
        self.position = (0, 0)
        
        # Settings
        self.light = LightSettings()
        self.shadow_settings = ShadowSettings()
        
        # Processing thread
        self.processing_thread: Optional[ProcessingThread] = None
        
        self._setup_ui()
        self._apply_dark_theme()
    
    def _apply_dark_theme(self):
        """Apply a modern dark theme."""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a2e;
            }
            QWidget {
                background-color: #1a1a2e;
                color: #eaeaea;
                font-family: 'Segoe UI', Arial;
            }
            QGroupBox {
                background-color: #16213e;
                border: 2px solid #0f3460;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 10px;
                font-weight: bold;
                font-size: 13px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
                color: #e94560;
            }
            QPushButton {
                background-color: #0f3460;
                color: #eaeaea;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #e94560;
            }
            QPushButton:pressed {
                background-color: #c73e54;
            }
            QPushButton:disabled {
                background-color: #2a2a4e;
                color: #666;
            }
            QSlider::groove:horizontal {
                border: 1px solid #0f3460;
                height: 8px;
                background: #16213e;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #e94560;
                border: none;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QSlider::handle:horizontal:hover {
                background: #ff6b6b;
            }
            QLabel {
                color: #eaeaea;
            }
            QSpinBox, QDoubleSpinBox {
                background-color: #16213e;
                border: 1px solid #0f3460;
                border-radius: 4px;
                padding: 5px;
                color: #eaeaea;
            }
            QStatusBar {
                background-color: #0f3460;
                color: #eaeaea;
            }
            QScrollArea {
                border: none;
            }
        """)
    
    def _setup_ui(self):
        """Setup the main UI."""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # Left panel - Controls
        left_panel = self._create_controls_panel()
        left_panel.setFixedWidth(380)
        
        # Right panel - Preview
        right_panel = self._create_preview_panel()
        
        main_layout.addWidget(left_panel)
        main_layout.addWidget(right_panel, 1)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready - Load foreground and background images to begin")
    
    def _create_controls_panel(self) -> QWidget:
        """Create the left control panel."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(15)
        
        # === Image Loading Section ===
        load_group = QGroupBox("📁 Load Images")
        load_layout = QVBoxLayout(load_group)
        
        self.btn_load_fg = QPushButton("🧍 Load Foreground")
        self.btn_load_fg.clicked.connect(self._load_foreground)
        load_layout.addWidget(self.btn_load_fg)
        
        self.btn_load_bg = QPushButton("🏫 Load Background")
        self.btn_load_bg.clicked.connect(self._load_background)
        load_layout.addWidget(self.btn_load_bg)
        
        self.btn_load_depth = QPushButton("🌫️ Load Depth Map (Optional)")
        self.btn_load_depth.clicked.connect(self._load_depth_map)
        load_layout.addWidget(self.btn_load_depth)
        
        layout.addWidget(load_group)
        
        # === Light Settings Section ===
        light_group = QGroupBox("💡 Light Settings")
        light_layout = QVBoxLayout(light_group)
        
        # Light Angle
        angle_layout = QHBoxLayout()
        angle_layout.addWidget(QLabel("Angle (0-360°):"))
        self.slider_angle = QSlider(Qt.Orientation.Horizontal)
        self.slider_angle.setRange(0, 360)
        self.slider_angle.setValue(int(self.light.angle))
        self.slider_angle.valueChanged.connect(self._on_light_changed)
        angle_layout.addWidget(self.slider_angle)
        self.label_angle = QLabel(f"{self.light.angle}°")
        self.label_angle.setFixedWidth(45)
        angle_layout.addWidget(self.label_angle)
        light_layout.addLayout(angle_layout)
        
        # Light Elevation
        elev_layout = QHBoxLayout()
        elev_layout.addWidget(QLabel("Elevation (0-90°):"))
        self.slider_elevation = QSlider(Qt.Orientation.Horizontal)
        self.slider_elevation.setRange(0, 90)
        self.slider_elevation.setValue(int(self.light.elevation))
        self.slider_elevation.valueChanged.connect(self._on_light_changed)
        elev_layout.addWidget(self.slider_elevation)
        self.label_elevation = QLabel(f"{self.light.elevation}°")
        self.label_elevation.setFixedWidth(45)
        elev_layout.addWidget(self.label_elevation)
        light_layout.addLayout(elev_layout)
        
        # Intensity
        int_layout = QHBoxLayout()
        int_layout.addWidget(QLabel("Intensity:"))
        self.slider_intensity = QSlider(Qt.Orientation.Horizontal)
        self.slider_intensity.setRange(0, 100)
        self.slider_intensity.setValue(int(self.light.intensity * 100))
        self.slider_intensity.valueChanged.connect(self._on_light_changed)
        int_layout.addWidget(self.slider_intensity)
        self.label_intensity = QLabel(f"{self.light.intensity:.2f}")
        self.label_intensity.setFixedWidth(45)
        int_layout.addWidget(self.label_intensity)
        light_layout.addLayout(int_layout)
        
        # Softness
        soft_layout = QHBoxLayout()
        soft_layout.addWidget(QLabel("Softness:"))
        self.slider_softness = QSlider(Qt.Orientation.Horizontal)
        self.slider_softness.setRange(0, 200)
        self.slider_softness.setValue(int(self.light.softness * 100))
        self.slider_softness.valueChanged.connect(self._on_light_changed)
        soft_layout.addWidget(self.slider_softness)
        self.label_softness = QLabel(f"{self.light.softness:.2f}")
        self.label_softness.setFixedWidth(45)
        soft_layout.addWidget(self.label_softness)
        light_layout.addLayout(soft_layout)
        
        layout.addWidget(light_group)
        
        # === Shadow Settings Section ===
        shadow_group = QGroupBox("🖤 Shadow Settings")
        shadow_layout = QVBoxLayout(shadow_group)
        
        # Contact Darkness
        cd_layout = QHBoxLayout()
        cd_layout.addWidget(QLabel("Contact Darkness:"))
        self.slider_contact_dark = QSlider(Qt.Orientation.Horizontal)
        self.slider_contact_dark.setRange(0, 100)
        self.slider_contact_dark.setValue(int(self.shadow_settings.contact_darkness * 100))
        self.slider_contact_dark.valueChanged.connect(self._on_shadow_changed)
        cd_layout.addWidget(self.slider_contact_dark)
        self.label_contact_dark = QLabel(f"{self.shadow_settings.contact_darkness:.2f}")
        self.label_contact_dark.setFixedWidth(45)
        cd_layout.addWidget(self.label_contact_dark)
        shadow_layout.addLayout(cd_layout)
        
        # Contact Sharpness
        cs_layout = QHBoxLayout()
        cs_layout.addWidget(QLabel("Contact Sharpness:"))
        self.slider_contact_sharp = QSlider(Qt.Orientation.Horizontal)
        self.slider_contact_sharp.setRange(0, 100)
        self.slider_contact_sharp.setValue(int(self.shadow_settings.contact_sharpness * 100))
        self.slider_contact_sharp.valueChanged.connect(self._on_shadow_changed)
        cs_layout.addWidget(self.slider_contact_sharp)
        self.label_contact_sharp = QLabel(f"{self.shadow_settings.contact_sharpness:.2f}")
        self.label_contact_sharp.setFixedWidth(45)
        cs_layout.addWidget(self.label_contact_sharp)
        shadow_layout.addLayout(cs_layout)
        
        # Falloff Distance
        fd_layout = QHBoxLayout()
        fd_layout.addWidget(QLabel("Falloff Distance:"))
        self.slider_falloff = QSlider(Qt.Orientation.Horizontal)
        self.slider_falloff.setRange(10, 300)
        self.slider_falloff.setValue(int(self.shadow_settings.falloff_distance * 100))
        self.slider_falloff.valueChanged.connect(self._on_shadow_changed)
        fd_layout.addWidget(self.slider_falloff)
        self.label_falloff = QLabel(f"{self.shadow_settings.falloff_distance:.2f}")
        self.label_falloff.setFixedWidth(45)
        fd_layout.addWidget(self.label_falloff)
        shadow_layout.addLayout(fd_layout)
        
        # Blur Growth
        bg_layout = QHBoxLayout()
        bg_layout.addWidget(QLabel("Blur Growth:"))
        self.slider_blur_growth = QSlider(Qt.Orientation.Horizontal)
        self.slider_blur_growth.setRange(0, 300)
        self.slider_blur_growth.setValue(int(self.shadow_settings.blur_growth * 100))
        self.slider_blur_growth.valueChanged.connect(self._on_shadow_changed)
        bg_layout.addWidget(self.slider_blur_growth)
        self.label_blur_growth = QLabel(f"{self.shadow_settings.blur_growth:.2f}")
        self.label_blur_growth.setFixedWidth(45)
        bg_layout.addWidget(self.label_blur_growth)
        shadow_layout.addLayout(bg_layout)
        
        layout.addWidget(shadow_group)
        
        # === Position Section ===
        pos_group = QGroupBox("📍 Subject Position")
        pos_layout = QVBoxLayout(pos_group)
        
        posx_layout = QHBoxLayout()
        posx_layout.addWidget(QLabel("X Offset:"))
        self.spin_pos_x = QSpinBox()
        self.spin_pos_x.setRange(-2000, 2000)
        self.spin_pos_x.setValue(0)
        self.spin_pos_x.valueChanged.connect(self._on_position_changed)
        posx_layout.addWidget(self.spin_pos_x)
        pos_layout.addLayout(posx_layout)
        
        posy_layout = QHBoxLayout()
        posy_layout.addWidget(QLabel("Y Offset:"))
        self.spin_pos_y = QSpinBox()
        self.spin_pos_y.setRange(-2000, 2000)
        self.spin_pos_y.setValue(0)
        self.spin_pos_y.valueChanged.connect(self._on_position_changed)
        posy_layout.addWidget(self.spin_pos_y)
        pos_layout.addLayout(posy_layout)
        
        layout.addWidget(pos_group)
        
        # === Action Buttons ===
        action_group = QGroupBox("⚡ Actions")
        action_layout = QVBoxLayout(action_group)
        
        self.btn_extract = QPushButton("✂️ Extract Subject")
        self.btn_extract.clicked.connect(self._extract_subject)
        self.btn_extract.setEnabled(False)
        action_layout.addWidget(self.btn_extract)
        
        self.btn_generate = QPushButton("🌑 Generate Shadow")
        self.btn_generate.clicked.connect(self._generate_shadow)
        self.btn_generate.setEnabled(False)
        action_layout.addWidget(self.btn_generate)
        
        self.btn_composite = QPushButton("🖼️ Create Composite")
        self.btn_composite.clicked.connect(self._create_composite)
        self.btn_composite.setEnabled(False)
        action_layout.addWidget(self.btn_composite)
        
        layout.addWidget(action_group)
        
        # === Export Section ===
        export_group = QGroupBox("💾 Export")
        export_layout = QVBoxLayout(export_group)
        
        self.btn_export_all = QPushButton("📦 Export All Images")
        self.btn_export_all.clicked.connect(self._export_all)
        self.btn_export_all.setEnabled(False)
        export_layout.addWidget(self.btn_export_all)
        
        layout.addWidget(export_group)
        
        layout.addStretch()
        scroll.setWidget(panel)
        return scroll
    
    def _create_preview_panel(self) -> QWidget:
        """Create the right preview panel."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(10)
        
        # Top row - Source images
        top_row = QHBoxLayout()
        
        # Foreground preview
        fg_group = QGroupBox("🧍 Foreground")
        fg_layout = QVBoxLayout(fg_group)
        self.label_fg_preview = QLabel("No image loaded")
        self.label_fg_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_fg_preview.setMinimumSize(250, 200)
        self.label_fg_preview.setStyleSheet("background-color: #0f0f23; border-radius: 4px;")
        fg_layout.addWidget(self.label_fg_preview)
        top_row.addWidget(fg_group)
        
        # Background preview
        bg_group = QGroupBox("🏫 Background")
        bg_layout = QVBoxLayout(bg_group)
        self.label_bg_preview = QLabel("No image loaded")
        self.label_bg_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_bg_preview.setMinimumSize(250, 200)
        self.label_bg_preview.setStyleSheet("background-color: #0f0f23; border-radius: 4px;")
        bg_layout.addWidget(self.label_bg_preview)
        top_row.addWidget(bg_group)
        
        layout.addLayout(top_row)
        
        # Middle row - Mask and Shadow
        mid_row = QHBoxLayout()
        
        # Mask preview
        mask_group = QGroupBox("✂️ Subject Mask")
        mask_layout = QVBoxLayout(mask_group)
        self.label_mask_preview = QLabel("Extract subject first")
        self.label_mask_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_mask_preview.setMinimumSize(250, 200)
        self.label_mask_preview.setStyleSheet("background-color: #0f0f23; border-radius: 4px;")
        mask_layout.addWidget(self.label_mask_preview)
        mid_row.addWidget(mask_group)
        
        # Shadow preview
        shadow_group = QGroupBox("🖤 Shadow")
        shadow_layout = QVBoxLayout(shadow_group)
        self.label_shadow_preview = QLabel("Generate shadow first")
        self.label_shadow_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_shadow_preview.setMinimumSize(250, 200)
        self.label_shadow_preview.setStyleSheet("background-color: #0f0f23; border-radius: 4px;")
        shadow_layout.addWidget(self.label_shadow_preview)
        mid_row.addWidget(shadow_group)
        
        layout.addLayout(mid_row)
        
        # Bottom - Composite result
        result_group = QGroupBox("🖼️ Final Composite")
        result_layout = QVBoxLayout(result_group)
        self.label_result_preview = QLabel("Create composite to see result")
        self.label_result_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_result_preview.setMinimumSize(500, 350)
        self.label_result_preview.setStyleSheet("background-color: #0f0f23; border-radius: 4px;")
        result_layout.addWidget(self.label_result_preview)
        
        layout.addWidget(result_group)
        
        return panel
    
    def _load_foreground(self):
        """Load foreground image."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Foreground Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )
        if path:
            self.foreground_image = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if self.foreground_image is not None:
                pixmap = numpy_to_qpixmap(self.foreground_image, 250)
                self.label_fg_preview.setPixmap(pixmap)
                self.status_bar.showMessage(f"Loaded foreground: {Path(path).name}")
                self._update_button_states()
    
    def _load_background(self):
        """Load background image."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Background Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )
        if path:
            self.background_image = cv2.imread(path)
            if self.background_image is not None:
                pixmap = numpy_to_qpixmap(self.background_image, 250)
                self.label_bg_preview.setPixmap(pixmap)
                self.status_bar.showMessage(f"Loaded background: {Path(path).name}")
                self._update_button_states()
    
    def _load_depth_map(self):
        """Load optional depth map."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Load Depth Map (Grayscale)", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tiff)"
        )
        if path:
            self.depth_map = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if self.depth_map is not None:
                self.status_bar.showMessage(f"Loaded depth map: {Path(path).name}")
                QMessageBox.information(self, "Depth Map", "Depth map loaded! Shadow will be warped based on depth.")
    
    def _update_button_states(self):
        """Update button enabled states."""
        has_fg = self.foreground_image is not None
        has_bg = self.background_image is not None
        has_mask = self.subject_mask is not None
        has_shadow = self.shadow_image is not None
        has_composite = self.composite_result is not None
        
        self.btn_extract.setEnabled(has_fg)
        self.btn_generate.setEnabled(has_mask)
        self.btn_composite.setEnabled(has_bg and has_mask and has_shadow)
        self.btn_export_all.setEnabled(has_composite)
    
    def _on_light_changed(self):
        """Handle light setting changes."""
        self.light.angle = self.slider_angle.value()
        self.light.elevation = self.slider_elevation.value()
        self.light.intensity = self.slider_intensity.value() / 100.0
        self.light.softness = self.slider_softness.value() / 100.0
        
        self.label_angle.setText(f"{self.light.angle}°")
        self.label_elevation.setText(f"{self.light.elevation}°")
        self.label_intensity.setText(f"{self.light.intensity:.2f}")
        self.label_softness.setText(f"{self.light.softness:.2f}")
    
    def _on_shadow_changed(self):
        """Handle shadow setting changes."""
        self.shadow_settings.contact_darkness = self.slider_contact_dark.value() / 100.0
        self.shadow_settings.contact_sharpness = self.slider_contact_sharp.value() / 100.0
        self.shadow_settings.falloff_distance = self.slider_falloff.value() / 100.0
        self.shadow_settings.blur_growth = self.slider_blur_growth.value() / 100.0
        
        self.label_contact_dark.setText(f"{self.shadow_settings.contact_darkness:.2f}")
        self.label_contact_sharp.setText(f"{self.shadow_settings.contact_sharpness:.2f}")
        self.label_falloff.setText(f"{self.shadow_settings.falloff_distance:.2f}")
        self.label_blur_growth.setText(f"{self.shadow_settings.blur_growth:.2f}")
    
    def _on_position_changed(self):
        """Handle position changes."""
        self.position = (self.spin_pos_x.value(), self.spin_pos_y.value())
    
    def _extract_subject(self):
        """Extract subject from foreground."""
        if self.foreground_image is None:
            return
        
        self.btn_extract.setEnabled(False)
        self.status_bar.showMessage("Extracting subject... Please wait")
        
        self.processing_thread = ProcessingThread(
            "extract_mask",
            image=self.foreground_image
        )
        self.processing_thread.finished.connect(self._on_processing_finished)
        self.processing_thread.error.connect(self._on_processing_error)
        self.processing_thread.start()
    
    def _generate_shadow(self):
        """Generate shadow from mask."""
        if self.subject_mask is None:
            return
        
        self.btn_generate.setEnabled(False)
        self.status_bar.showMessage("Generating shadow... Please wait")
        
        self.processing_thread = ProcessingThread(
            "generate_shadow",
            mask=self.subject_mask,
            light=self.light,
            settings=self.shadow_settings,
            depth_map=self.depth_map
        )
        self.processing_thread.finished.connect(self._on_processing_finished)
        self.processing_thread.error.connect(self._on_processing_error)
        self.processing_thread.start()
    
    def _create_composite(self):
        """Create final composite image."""
        # Check each variable individually (numpy arrays can't be compared with None using 'in')
        if (self.foreground_image is None or 
            self.background_image is None or 
            self.subject_mask is None or 
            self.shadow_image is None):
            return
        
        self.btn_composite.setEnabled(False)
        self.status_bar.showMessage("Creating composite... Please wait")
        
        self.processing_thread = ProcessingThread(
            "composite",
            foreground=self.foreground_image,
            background=self.background_image,
            mask=self.subject_mask,
            shadow=self.shadow_image,
            position=self.position
        )
        self.processing_thread.finished.connect(self._on_processing_finished)
        self.processing_thread.error.connect(self._on_processing_error)
        self.processing_thread.start()
    
    def _on_processing_finished(self, result):
        """Handle processing completion."""
        task_type = result[0]
        
        if task_type == 'mask':
            self.subject_mask = result[1]
            pixmap = numpy_to_qpixmap(self.subject_mask, 250)
            self.label_mask_preview.setPixmap(pixmap)
            self.status_bar.showMessage("Subject extracted successfully!")
        
        elif task_type == 'shadow':
            self.shadow_image = result[1]
            pixmap = numpy_to_qpixmap(self.shadow_image.astype(np.uint8), 250)
            self.label_shadow_preview.setPixmap(pixmap)
            self.status_bar.showMessage("Shadow generated successfully!")
        
        elif task_type == 'composite':
            self.composite_result = result[1]
            pixmap = numpy_to_qpixmap(self.composite_result, 500)
            self.label_result_preview.setPixmap(pixmap)
            self.status_bar.showMessage("Composite created successfully!")
        
        self._update_button_states()
    
    def _on_processing_error(self, error_msg):
        """Handle processing errors."""
        QMessageBox.critical(self, "Error", f"Processing failed: {error_msg}")
        self.status_bar.showMessage(f"Error: {error_msg}")
        self._update_button_states()
    
    def _export_all(self):
        """Export all output images."""
        folder = QFileDialog.getExistingDirectory(self, "Select Export Folder")
        if not folder:
            return
        
        try:
            # Export composite
            if self.composite_result is not None:
                cv2.imwrite(os.path.join(folder, "composite.png"), self.composite_result)
            
            # Export shadow
            if self.shadow_image is not None:
                cv2.imwrite(os.path.join(folder, "shadow_only.png"), self.shadow_image.astype(np.uint8))
            
            # Export mask
            if self.subject_mask is not None:
                cv2.imwrite(os.path.join(folder, "mask_debug.png"), self.subject_mask)
            
            self.status_bar.showMessage(f"Exported all images to {folder}")
            QMessageBox.information(self, "Export Complete", f"All images exported to:\n{folder}")
        
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Failed to export: {str(e)}")


def run_gui():
    """Run the GUI application."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    window = ShadowGeneratorGUI()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    run_gui()
