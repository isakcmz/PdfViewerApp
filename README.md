# 📄 PDF Viewer Desktop App

Python ve PyQt5 kullanılarak geliştirilmiş modern bir masaüstü PDF görüntüleme uygulamasıdır.
PDF dosyalarını açabilir, kaydırarak gezebilir, zoom yapabilir ve belge içinde metin araması gerçekleştirebilirsiniz.

---

## 🚀 Özellikler

* 📂 PDF dosyası seçme ve görüntüleme
* 📜 Kaydırmalı (scroll) sayfa görüntüleme
* ⚡ Lazy loading ile performanslı sayfa yükleme
* 🔍 PDF içinde metin arama (Ctrl + F)
* 🔁 Arama sonuçları arasında ileri / geri gezinme
* 🟨 Aranan metinleri sayfa üzerinde highlight etme
* 🔎 Zoom in / Zoom out
* 🖱️ Ctrl + Mouse Wheel ile zoom
* 🎨 Qt Designer ile hazırlanmış arayüz

---

## 🛠️ Kullanılan Teknolojiler

* Python
* PyQt5
* PyMuPDF (fitz)
* Qt Designer

---

## 📁 Proje Yapısı

```
project-folder/
│
├── main.py          # Eski (manuel UI) sürüm
├── main2.py         # Qt Designer ile çalışan ana sürüm
├── pdf_viewer.ui    # Qt Designer arayüz dosyası
├── README.md
├── requirements.txt
├── .gitignore
```

---

## ⚙️ Kurulum

### 1. Projeyi klonla

```
git clone https://github.com/KULLANICI_ADIN/REPO_ADIN.git
cd REPO_ADIN
```

### 2. Gerekli paketleri yükle

```
pip install -r requirements.txt
```

Eğer requirements.txt yoksa:

```
pip install PyQt5 PyMuPDF
```

---

## ▶️ Çalıştırma

```
python main2.py
```

veya

```
py main2.py
```

---

## ⌨️ Kullanım

* 📂 **PDF açmak için:** `PDF Seç` butonu
* 🔍 **Arama yapmak için:** `Ctrl + F`
* 🔎 **Zoom yapmak için:**

  * Butonlar ile
  * veya `Ctrl + Mouse Wheel`
* 🔁 **Sonuçlar arasında gezinmek için:**

  * `Önceki Sonuç` / `Sonraki Sonuç`

---

## ⚠️ Notlar

* `main.py` dosyası eski sürüm olarak tutulmaktadır
* Aktif kullanılan sürüm: **main2.py**
* Arama özelliği sadece **metin içeren PDF’lerde** çalışır
* Taranmış (resim tabanlı) PDF’lerde arama çalışmayabilir (OCR gerekir)

---

## 💡 Geliştirme Fikirleri

* 📑 Sol tarafta küçük sayfa önizleme paneli
* 📐 Fit to width (sayfayı genişliğe sığdır)
* 🌙 Dark mode (koyu tema)
* 🧠 OCR desteği
* 📌 Daha gelişmiş arama sistemi

---

## 📦 requirements.txt

```
PyQt5
PyMuPDF
```

---

## 🚫 .gitignore

```
__pycache__/
*.pyc
*.pyo
*.pyd
.venv/
venv/
env/
.idea/
.vscode/
*.log
```

---

## 👨‍💻 Geliştirici

Bu proje öğrenme ve geliştirme amacıyla hazırlanmıştır.
