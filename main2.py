import sys
import fitz  # PyMuPDF

from PyQt5 import uic
from PyQt5.QtCore import Qt, QTimer, QRectF, pyqtSignal
from PyQt5.QtGui import QImage, QKeySequence, QPainter, QColor, QPixmap, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QShortcut,
    QVBoxLayout,
    QWidget,
    QSizePolicy,
)


class CustomScrollArea(QScrollArea):
    ctrlWheelZoom = pyqtSignal(int, int, int)

    def wheelEvent(self, event):
        if QApplication.keyboardModifiers() == Qt.ControlModifier:
            delta = event.angleDelta().y()
            mouse_x = event.position().x()
            mouse_y = event.position().y()

            if delta > 0:
                self.ctrlWheelZoom.emit(1, int(mouse_x), int(mouse_y))
            elif delta < 0:
                self.ctrlWheelZoom.emit(-1, int(mouse_x), int(mouse_y))

            event.accept()
            return

        super().wheelEvent(event)


class PdfViewerWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # UI dosyasını yükle
        uic.loadUi("pdf_viewer.ui", self)

        # Scroll area'yı custom hale getireceğiz
        self.setup_custom_scroll_area()

        # Designer'dan gelen widget'ları al
        self.get_widgets()

        # Veri alanları
        self.pdf_document = None
        self.pdf_path = None
        self.zoom_factor = 1.2

        self.search_results = []
        self.current_search_index = -1
        self.page_highlights = {}

        self.page_cards = []
        self.page_image_labels = []
        self.rendered_pages = set()

        # UI ayarları
        self.setup_ui_styles()
        self.init_shortcuts()
        self.connect_signals()

    def setup_custom_scroll_area(self):
        old_scroll = self.findChild(QScrollArea, "pdfScrollArea")
        if old_scroll is None:
            raise Exception("pdfScrollArea bulunamadı. Qt Designer objectName kontrol et.")

        parent_layout = old_scroll.parentWidget().layout()
        if parent_layout is None:
            raise Exception("pdfScrollArea parent layout bulunamadı.")

        index = parent_layout.indexOf(old_scroll)

        # Eski content widget
        old_container = old_scroll.widget()

        # Yeni custom scroll area
        self.pdfScrollArea = CustomScrollArea(old_scroll.parentWidget())
        self.pdfScrollArea.setObjectName("pdfScrollArea")
        self.pdfScrollArea.setWidgetResizable(True)
        self.pdfScrollArea.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.pdfScrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.pdfScrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.pdfScrollArea.setStyleSheet("""
            QScrollArea {
                background: #e9ecef;
                border: none;
            }
        """)

        if old_container is None:
            old_container = QWidget()
            old_container.setObjectName("pagesContainer")

        self.pdfScrollArea.setWidget(old_container)

        parent_layout.removeWidget(old_scroll)
        old_scroll.deleteLater()
        parent_layout.insertWidget(index, self.pdfScrollArea)

    def get_widgets(self):
        # Toolbar
        self.openButton = self.findChild(QWidget, "openButton")
        self.zoomOutButton = self.findChild(QWidget, "zoomOutButton")
        self.zoomInButton = self.findChild(QWidget, "zoomInButton")
        self.resetZoomButton = self.findChild(QWidget, "resetZoomButton")
        self.zoomLabel = self.findChild(QLabel, "zoomLabel")

        # Search
        self.searchInput = self.findChild(QWidget, "searchInput")
        self.searchButton = self.findChild(QWidget, "searchButton")
        self.clearSearchButton = self.findChild(QWidget, "clearSearchButton")
        self.prevResultButton = self.findChild(QWidget, "prevResultButton")
        self.nextResultButton = self.findChild(QWidget, "nextResultButton")
        self.searchInfoLabel = self.findChild(QLabel, "searchInfoLabel")

        # Pages
        self.pagesContainer = self.findChild(QWidget, "pagesContainer")
        self.emptyLabel = self.findChild(QLabel, "emptyLabel")

        if self.pagesContainer is None:
            raise Exception("pagesContainer bulunamadı. Qt Designer objectName kontrol et.")

        # pagesContainer layout yoksa oluştur
        if self.pagesContainer.layout() is None:
            self.pagesLayout = QVBoxLayout()
            self.pagesLayout.setContentsMargins(20, 20, 20, 20)
            self.pagesLayout.setSpacing(25)
            self.pagesContainer.setLayout(self.pagesLayout)
        else:
            self.pagesLayout = self.pagesContainer.layout()
            self.pagesLayout.setContentsMargins(20, 20, 20, 20)
            self.pagesLayout.setSpacing(25)

    def setup_ui_styles(self):
        self.prevResultButton.setEnabled(False)
        self.nextResultButton.setEnabled(False)
        self.clearSearchButton.setEnabled(False)

        if self.emptyLabel is not None:
            self.emptyLabel.setAlignment(Qt.AlignCenter)
            self.emptyLabel.setMinimumHeight(500)
            self.emptyLabel.setStyleSheet("""
                QLabel {
                    background: white;
                    border: 2px dashed #b0b0b0;
                    border-radius: 12px;
                    font-size: 18px;
                    color: #666;
                    padding: 20px;
                }
            """)

    def connect_signals(self):
        self.openButton.clicked.connect(self.open_pdf)
        self.zoomInButton.clicked.connect(self.zoom_in)
        self.zoomOutButton.clicked.connect(self.zoom_out)
        self.resetZoomButton.clicked.connect(self.reset_zoom)

        self.searchButton.clicked.connect(self.search_text)
        self.clearSearchButton.clicked.connect(self.clear_search)
        self.prevResultButton.clicked.connect(self.go_to_previous_result)
        self.nextResultButton.clicked.connect(self.go_to_next_result)
        self.searchInput.returnPressed.connect(self.search_text)

        self.pdfScrollArea.verticalScrollBar().valueChanged.connect(self.on_scroll_changed)
        self.pdfScrollArea.ctrlWheelZoom.connect(self.handle_ctrl_wheel_zoom)

    def init_shortcuts(self):
        self.ctrl_f_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.ctrl_f_shortcut.activated.connect(self.focus_search_input)

    def focus_search_input(self):
        self.searchInput.setFocus()
        self.searchInput.selectAll()

    def clear_pages(self):
        self.page_cards = []
        self.page_image_labels = []
        self.rendered_pages = set()

        while self.pagesLayout.count():
            item = self.pagesLayout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def reset_search_state(self):
        self.search_results = []
        self.current_search_index = -1
        self.page_highlights = {}
        self.searchInfoLabel.setText("Sonuç: -")
        self.prevResultButton.setEnabled(False)
        self.nextResultButton.setEnabled(False)
        self.clearSearchButton.setEnabled(False)

    def open_pdf(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "PDF Dosyası Seç",
            "",
            "PDF Files (*.pdf)"
        )

        if not file_path:
            return

        try:
            self.pdf_document = fitz.open(file_path)
            self.pdf_path = file_path
            self.zoom_factor = 1.2
            self.reset_search_state()
            self.build_page_placeholders()
            self.update_zoom_label()

            QTimer.singleShot(100, self.render_visible_pages)

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"PDF açılırken hata oluştu:\n{str(e)}")

    def build_page_placeholders(self):
        if self.pdf_document is None:
            return

        self.clear_pages()

        total_pages = len(self.pdf_document)

        for page_index in range(total_pages):
            page_card = QWidget()
            page_card.setStyleSheet("""
                QWidget {
                    background: white;
                    border: 1px solid #d9d9d9;
                    border-radius: 12px;
                }
            """)

            page_card_layout = QVBoxLayout()
            page_card_layout.setContentsMargins(18, 18, 18, 18)
            page_card_layout.setSpacing(10)
            page_card.setLayout(page_card_layout)

            page_title = QLabel(f"Sayfa {page_index + 1}")
            page_title.setAlignment(Qt.AlignCenter)
            page_title.setStyleSheet("""
                QLabel {
                    border: none;
                    background: transparent;
                    font-size: 15px;
                    font-weight: bold;
                    color: #444;
                }
            """)

            page_image_label = QLabel("Yükleniyor...")
            page_image_label.setAlignment(Qt.AlignCenter)
            page_image_label.setMinimumSize(650, 850)
            page_image_label.setStyleSheet("""
                QLabel {
                    background: #f8f9fa;
                    border: 1px solid #ececec;
                    padding: 8px;
                    color: #777;
                    font-size: 16px;
                }
            """)
            page_image_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            page_card_layout.addWidget(page_title)
            page_card_layout.addWidget(page_image_label, alignment=Qt.AlignCenter)

            self.pagesLayout.addWidget(page_card)

            self.page_cards.append(page_card)
            self.page_image_labels.append(page_image_label)

        self.pagesLayout.addStretch()

    def create_page_pixmap(self, page, page_index):
        matrix = fitz.Matrix(self.zoom_factor, self.zoom_factor)
        pix = page.get_pixmap(matrix=matrix, alpha=False)

        q_image = QImage(
            pix.samples,
            pix.width,
            pix.height,
            pix.stride,
            QImage.Format_RGB888
        )

        pixmap = QPixmap.fromImage(q_image.copy())

        highlight_rects = self.page_highlights.get(page_index, [])
        if highlight_rects:
            painter = QPainter(pixmap)
            fill_color = QColor(255, 235, 59, 110)
            border_color = QColor(230, 180, 0, 180)
            pen = QPen(border_color)
            pen.setWidth(2)
            painter.setPen(pen)
            painter.setBrush(fill_color)

            for rect in highlight_rects:
                scaled_rect = QRectF(
                    rect.x0 * self.zoom_factor,
                    rect.y0 * self.zoom_factor,
                    rect.width * self.zoom_factor,
                    rect.height * self.zoom_factor,
                )
                painter.drawRect(scaled_rect)

            painter.end()

        return pixmap

    def render_page(self, page_index):
        if self.pdf_document is None:
            return

        if page_index < 0 or page_index >= len(self.page_image_labels):
            return

        if page_index in self.rendered_pages:
            return

        try:
            page = self.pdf_document.load_page(page_index)
            pixmap = self.create_page_pixmap(page, page_index)

            label = self.page_image_labels[page_index]
            label.setPixmap(pixmap)
            label.setText("")
            label.adjustSize()

            self.rendered_pages.add(page_index)

        except Exception as e:
            print(f"Sayfa render hatası ({page_index + 1}): {e}")

    def render_visible_pages(self):
        if self.pdf_document is None:
            return

        try:
            scroll_value = self.pdfScrollArea.verticalScrollBar().value()
            viewport_height = self.pdfScrollArea.viewport().height()

            visible_top = scroll_value - 800
            visible_bottom = scroll_value + viewport_height + 800

            for page_index, card in enumerate(self.page_cards):
                card_top = card.y()
                card_bottom = card.y() + card.height()

                is_near_visible = not (card_bottom < visible_top or card_top > visible_bottom)

                if is_near_visible:
                    self.render_page(page_index)

        except Exception as e:
            print(f"Görünür sayfa render hatası: {e}")

    def on_scroll_changed(self):
        QTimer.singleShot(10, self.render_visible_pages)

    def update_zoom_label(self):
        zoom_percent = int(self.zoom_factor * 100)
        self.zoomLabel.setText(f"Zoom: %{zoom_percent}")

    def rerender_after_zoom_or_search_change(self):
        if self.pdf_document is None:
            return

        self.rendered_pages = set()

        for label in self.page_image_labels:
            label.clear()
            label.setText("Yükleniyor...")
            label.setMinimumSize(650, 850)

        self.update_zoom_label()
        QTimer.singleShot(100, self.render_visible_pages)

    def zoom_in(self):
        if self.pdf_document is None:
            return

        self.zoom_factor += 0.2
        self.rerender_after_zoom_or_search_change()

    def zoom_out(self):
        if self.pdf_document is None:
            return

        if self.zoom_factor > 0.4:
            self.zoom_factor -= 0.2
            self.rerender_after_zoom_or_search_change()

    def reset_zoom(self):
        if self.pdf_document is None:
            return

        self.zoom_factor = 1.2
        self.rerender_after_zoom_or_search_change()

    def handle_ctrl_wheel_zoom(self, direction, mouse_x, mouse_y):
        if self.pdf_document is None:
            return

        old_zoom = self.zoom_factor

        if direction > 0:
            new_zoom = self.zoom_factor + 0.1
        else:
            new_zoom = self.zoom_factor - 0.1
            if new_zoom < 0.5:
                return

        hbar = self.pdfScrollArea.horizontalScrollBar()
        vbar = self.pdfScrollArea.verticalScrollBar()

        old_h_value = hbar.value()
        old_v_value = vbar.value()

        content_x_before = old_h_value + mouse_x
        content_y_before = old_v_value + mouse_y

        scale_ratio = new_zoom / old_zoom

        self.zoom_factor = new_zoom
        self.rerender_after_zoom_or_search_change()

        def restore_zoom_position():
            new_content_x = content_x_before * scale_ratio
            new_content_y = content_y_before * scale_ratio

            new_h_value = int(new_content_x - mouse_x)
            new_v_value = int(new_content_y - mouse_y)

            hbar.setValue(max(0, new_h_value))
            vbar.setValue(max(0, new_v_value))

        QTimer.singleShot(140, restore_zoom_position)

    def search_text(self):
        if self.pdf_document is None:
            QMessageBox.warning(self, "Uyarı", "Önce bir PDF seçmelisiniz.")
            return

        query = self.searchInput.text().strip()
        if not query:
            QMessageBox.warning(self, "Uyarı", "Lütfen aranacak kelimeyi girin.")
            return

        self.search_results = []
        self.current_search_index = -1
        self.page_highlights = {}

        try:
            for page_index in range(len(self.pdf_document)):
                page = self.pdf_document.load_page(page_index)
                found_rects = page.search_for(query)

                if found_rects:
                    self.page_highlights[page_index] = found_rects.copy()

                for rect in found_rects:
                    self.search_results.append({
                        "page_index": page_index,
                        "rect": rect
                    })

            if not self.search_results:
                self.searchInfoLabel.setText("Sonuç: Bulunamadı")
                self.prevResultButton.setEnabled(False)
                self.nextResultButton.setEnabled(False)
                self.clearSearchButton.setEnabled(False)
                self.rerender_after_zoom_or_search_change()

                QMessageBox.information(
                    self,
                    "Arama Sonucu",
                    f"'{query}' metni PDF içinde bulunamadı."
                )
                return

            self.current_search_index = 0
            self.prevResultButton.setEnabled(True)
            self.nextResultButton.setEnabled(True)
            self.clearSearchButton.setEnabled(True)

            self.rerender_after_zoom_or_search_change()
            self.update_search_info()

            QTimer.singleShot(150, lambda: self.go_to_result(self.current_search_index))

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Arama sırasında hata oluştu:\n{str(e)}")

    def clear_search(self):
        self.searchInput.clear()
        self.reset_search_state()
        if self.pdf_document is not None:
            self.rerender_after_zoom_or_search_change()

    def update_search_info(self):
        total = len(self.search_results)

        if total == 0 or self.current_search_index == -1:
            self.searchInfoLabel.setText("Sonuç: -")
            return

        current = self.current_search_index + 1
        page_no = self.search_results[self.current_search_index]["page_index"] + 1
        self.searchInfoLabel.setText(f"Sonuç: {current} / {total} | Sayfa {page_no}")

    def go_to_result(self, result_index):
        if not self.search_results:
            return

        if result_index < 0 or result_index >= len(self.search_results):
            return

        page_index = self.search_results[result_index]["page_index"]

        if page_index < 0 or page_index >= len(self.page_cards):
            return

        page_card = self.page_cards[page_index]
        self.pdfScrollArea.ensureWidgetVisible(page_card, 20, 20)
        self.highlight_selected_page(page_index)
        self.render_page(page_index)
        self.update_search_info()

        QTimer.singleShot(50, self.render_visible_pages)

    def highlight_selected_page(self, selected_page_index):
        for i, page_card in enumerate(self.page_cards):
            if i == selected_page_index:
                page_card.setStyleSheet("""
                    QWidget {
                        background: white;
                        border: 3px solid #f0b400;
                        border-radius: 12px;
                    }
                """)
            else:
                page_card.setStyleSheet("""
                    QWidget {
                        background: white;
                        border: 1px solid #d9d9d9;
                        border-radius: 12px;
                    }
                """)

    def go_to_next_result(self):
        if not self.search_results:
            return

        self.current_search_index += 1
        if self.current_search_index >= len(self.search_results):
            self.current_search_index = 0

        self.go_to_result(self.current_search_index)

    def go_to_previous_result(self):
        if not self.search_results:
            return

        self.current_search_index -= 1
        if self.current_search_index < 0:
            self.current_search_index = len(self.search_results) - 1

        self.go_to_result(self.current_search_index)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PdfViewerWindow()
    window.show()
    sys.exit(app.exec_())