import sys
import fitz  # PyMuPDF

from PyQt5.QtCore import Qt, QTimer, QRectF, pyqtSignal
from PyQt5.QtGui import QImage, QKeySequence, QPainter, QColor, QPixmap, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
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




# versiyon tamamlandı

class PdfViewerWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Görüntüleyici")
        self.resize(1200, 850)

        self.pdf_document = None
        self.pdf_path = None
        self.zoom_factor = 1.2

        # Arama durumu
        self.search_results = []
        self.current_search_index = -1
        self.page_highlights = {}  # {page_index: [fitz.Rect, ...]}

        # Sayfa widgetları
        self.page_cards = []
        self.page_image_labels = []
        self.rendered_pages = set()

        self.init_ui()
        self.init_shortcuts()

    def init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(15, 15, 15, 15)
        self.main_layout.setSpacing(12)
        self.central_widget.setLayout(self.main_layout)

        # Üst araç çubuğu
        self.toolbar_layout = QHBoxLayout()
        self.toolbar_layout.setSpacing(10)

        self.open_button = QPushButton("PDF Seç")
        self.zoom_out_button = QPushButton("Zoom -")
        self.zoom_in_button = QPushButton("Zoom +")
        self.reset_zoom_button = QPushButton("Sıfırla")

        self.zoom_label = QLabel("Zoom: %100")
        self.zoom_label.setAlignment(Qt.AlignCenter)

        self.toolbar_layout.addWidget(self.open_button)
        self.toolbar_layout.addWidget(self.zoom_out_button)
        self.toolbar_layout.addWidget(self.zoom_in_button)
        self.toolbar_layout.addWidget(self.reset_zoom_button)
        self.toolbar_layout.addStretch()
        self.toolbar_layout.addWidget(self.zoom_label)

        self.main_layout.addLayout(self.toolbar_layout)

        # Arama alanı
        self.search_layout = QHBoxLayout()
        self.search_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("PDF içinde ara... (Ctrl+F)")

        self.search_button = QPushButton("Ara")
        self.clear_search_button = QPushButton("Temizle")
        self.prev_result_button = QPushButton("Önceki Sonuç")
        self.next_result_button = QPushButton("Sonraki Sonuç")

        self.search_info_label = QLabel("Sonuç: -")
        self.search_info_label.setMinimumWidth(240)

        self.search_layout.addWidget(self.search_input)
        self.search_layout.addWidget(self.search_button)
        self.search_layout.addWidget(self.clear_search_button)
        self.search_layout.addWidget(self.prev_result_button)
        self.search_layout.addWidget(self.next_result_button)
        self.search_layout.addWidget(self.search_info_label)

        self.main_layout.addLayout(self.search_layout)

        # Scroll alanı
        self.scroll_area = CustomScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background: #e9ecef;
                border: none;
            }
        """)

        self.pages_container = QWidget()
        self.pages_layout = QVBoxLayout()
        self.pages_layout.setContentsMargins(20, 20, 20, 20)
        self.pages_layout.setSpacing(25)
        self.pages_container.setLayout(self.pages_layout)

        self.scroll_area.setWidget(self.pages_container)
        self.main_layout.addWidget(self.scroll_area)

        self.empty_label = QLabel("Henüz bir PDF seçilmedi.")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setMinimumHeight(500)
        self.empty_label.setStyleSheet("""
            QLabel {
                background: white;
                border: 2px dashed #b0b0b0;
                border-radius: 12px;
                font-size: 18px;
                color: #666;
                padding: 20px;
            }
        """)
        self.pages_layout.addWidget(self.empty_label)

        self.prev_result_button.setEnabled(False)
        self.next_result_button.setEnabled(False)
        self.clear_search_button.setEnabled(False)

        self.open_button.clicked.connect(self.open_pdf)
        self.zoom_in_button.clicked.connect(self.zoom_in)
        self.zoom_out_button.clicked.connect(self.zoom_out)
        self.reset_zoom_button.clicked.connect(self.reset_zoom)

        self.search_button.clicked.connect(self.search_text)
        self.clear_search_button.clicked.connect(self.clear_search)
        self.prev_result_button.clicked.connect(self.go_to_previous_result)
        self.next_result_button.clicked.connect(self.go_to_next_result)
        self.search_input.returnPressed.connect(self.search_text)

        self.scroll_area.verticalScrollBar().valueChanged.connect(self.on_scroll_changed)
        
        self.scroll_area.ctrlWheelZoom.connect(self.handle_ctrl_wheel_zoom)

    def init_shortcuts(self):
        self.ctrl_f_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.ctrl_f_shortcut.activated.connect(self.focus_search_input)

    def focus_search_input(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def clear_pages(self):
        self.page_cards = []
        self.page_image_labels = []
        self.rendered_pages = set()

        while self.pages_layout.count():
            item = self.pages_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def reset_search_state(self):
        self.search_results = []
        self.current_search_index = -1
        self.page_highlights = {}
        self.search_info_label.setText("Sonuç: -")
        self.prev_result_button.setEnabled(False)
        self.next_result_button.setEnabled(False)
        self.clear_search_button.setEnabled(False)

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

            self.pages_layout.addWidget(page_card)

            self.page_cards.append(page_card)
            self.page_image_labels.append(page_image_label)

        self.pages_layout.addStretch()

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

        # Highlightları görüntünün üstüne çiz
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
            scroll_value = self.scroll_area.verticalScrollBar().value()
            viewport_height = self.scroll_area.viewport().height()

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
        self.zoom_label.setText(f"Zoom: %{zoom_percent}")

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

        # Zoom öncesi scrollbar değerleri
        hbar = self.scroll_area.horizontalScrollBar()
        vbar = self.scroll_area.verticalScrollBar()

        old_h_value = hbar.value()
        old_v_value = vbar.value()

        # Mouse'un içerik üzerindeki gerçek konumunu bul
        content_x_before = old_h_value + mouse_x
        content_y_before = old_v_value + mouse_y

        # Oranı hesapla
        scale_ratio = new_zoom / old_zoom

        # Yeni zoom'u uygula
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



    def reset_zoom(self):
        if self.pdf_document is None:
            return

        self.zoom_factor = 1.0
        self.rerender_after_zoom_or_search_change()

    def search_text(self):
        if self.pdf_document is None:
            QMessageBox.warning(self, "Uyarı", "Önce bir PDF seçmelisiniz.")
            return

        query = self.search_input.text().strip()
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
                self.search_info_label.setText("Sonuç: Bulunamadı")
                self.prev_result_button.setEnabled(False)
                self.next_result_button.setEnabled(False)
                self.clear_search_button.setEnabled(False)
                self.rerender_after_zoom_or_search_change()

                QMessageBox.information(
                    self,
                    "Arama Sonucu",
                    f"'{query}' metni PDF içinde bulunamadı."
                )
                return

            self.current_search_index = 0
            self.prev_result_button.setEnabled(True)
            self.next_result_button.setEnabled(True)
            self.clear_search_button.setEnabled(True)

            self.rerender_after_zoom_or_search_change()
            self.update_search_info()

            QTimer.singleShot(150, lambda: self.go_to_result(self.current_search_index))

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Arama sırasında hata oluştu:\n{str(e)}")

    def clear_search(self):
        self.search_input.clear()
        self.reset_search_state()
        if self.pdf_document is not None:
            self.rerender_after_zoom_or_search_change()

    def update_search_info(self):
        total = len(self.search_results)

        if total == 0 or self.current_search_index == -1:
            self.search_info_label.setText("Sonuç: -")
            return

        current = self.current_search_index + 1
        page_no = self.search_results[self.current_search_index]["page_index"] + 1
        self.search_info_label.setText(f"Sonuç: {current} / {total} | Sayfa {page_no}")

    def go_to_result(self, result_index):
        if not self.search_results:
            return

        if result_index < 0 or result_index >= len(self.search_results):
            return

        page_index = self.search_results[result_index]["page_index"]

        if page_index < 0 or page_index >= len(self.page_cards):
            return

        page_card = self.page_cards[page_index]
        self.scroll_area.ensureWidgetVisible(page_card, 20, 20)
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