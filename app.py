import sys
import hashlib
import datetime
import uuid 
import os 
from PyQt5 import QtWidgets, uic
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox, QLabel, QDialog, QTableWidgetItem, QInputDialog, QLineEdit, QPushButton, QVBoxLayout

# --- YENİ BAĞLANTILAR: MongoDB Atlas Uyumlu İçe Aktarmalar ---
from pymongo.mongo_client import MongoClient 
from pymongo.server_api import ServerApi 
# -----------------------------------------------------------------

# --- KRİTİK EKLENTİ: PyInstaller Dosya Yolu Çözümü ---
def resource_path(relative_path):
    """ Kaynak dosyalara doğru yolu verir, PyInstaller (onefile) modunda çalışır. """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Geliştirme modunda (PyInstaller kullanılmadığında) mevcut dizini kullan
        base_path = os.path.abspath(os.path.dirname(sys.argv[0]))

    return os.path.join(base_path, relative_path)
# -----------------------------------------------------------------

# --- GENEL FONKSİYONLAR ---

def hash_password(password):
    """Girilen şifreyi SHA-256 algoritması ile hash'ler."""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

# --- SAYFA SINIFLARI ---

class KayitPenceresi(QDialog):
    """Kullanıcı kaydı için açılan pencere."""
    def __init__(self, users_collection):
        super().__init__()
        self.setWindowTitle("Kayıt Ol")
        self.users_collection = users_collection

        self.layout = QVBoxLayout()
        
        self.username_label = QLabel("Kullanıcı Adı:")
        self.username_input = QLineEdit()
        self.layout.addWidget(self.username_label)
        self.layout.addWidget(self.username_input)

        self.password_label = QLabel("Şifre:")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.layout.addWidget(self.password_label)
        self.layout.addWidget(self.password_input)

        self.kaydet_button = QPushButton("Kaydet")
        self.kaydet_button.clicked.connect(self.kaydetKullanici)
        self.layout.addWidget(self.kaydet_button)
        
        self.setLayout(self.layout)

    def kaydetKullanici(self):
        kullanici_adi = self.username_input.text().strip()
        sifre = self.password_input.text().strip()
        
        if not kullanici_adi or not sifre:
            QMessageBox.warning(self, "Hata", "Lütfen tüm alanları doldurun.")
            return
            
        existing_user = self.users_collection.find_one({"kullanici_adi": kullanici_adi})
        if existing_user:
            QMessageBox.warning(self, "Hata", "Bu kullanıcı adı zaten mevcut.")
            return

        try:
            hashed_sifre = hash_password(sifre)
            user_data = {
                "kullanici_adi": kullanici_adi,
                "sifre": hashed_sifre
            }
            self.users_collection.insert_one(user_data)
            QMessageBox.information(self, "Başarılı", f"'{kullanici_adi}' adlı kullanıcı başarıyla kaydedildi.")
            self.close()
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Kullanıcı kaydedilirken bir hata oluştu: {e}")

# ---

class KisiDetayPage(QMainWindow):
    """Kişi Detay Sayfasını temsil eden sınıf."""
    def __init__(self, parent, kisi_bilgileri):
        super().__init__(parent)
        self.parent = parent
        self.kisi_bilgileri = kisi_bilgileri
        self.ui = uic.loadUi(resource_path("kisi_detay_sayfasi.ui"), self) 
        self.setWindowTitle(f"{kisi_bilgileri.get('isim_soyisim', '')} Detay Sayfası")

        # Buton bağlantıları
        self.ui.guncelleButton.clicked.connect(self.borclariGuncelle)
        self.ui.geriDonButton.clicked.connect(self.geriDon)
        
        # Ürün tablosu buton ve bağlantıları
        self.ui.ekleUrunButton.clicked.connect(self.urunEkleDialog)
        self.ui.silUrunButton.clicked.connect(self.urunSil)

        # Verileri ekrana yükleme
        self.ui.isimLineEdit.setText(self.kisi_bilgileri.get("isim_soyisim", ""))
        self.ui.tcNoLineEdit.setText(self.kisi_bilgileri.get("tc_no", ""))
        self.ui.borc1LineEdit.setText(str(self.kisi_bilgileri.get("borc1", 0.0)))
        self.ui.borc2LineEdit.setText(str(self.kisi_bilgileri.get("borc2", 0.0)))
        self.ui.borc3LineEdit.setText(str(self.kisi_bilgileri.get("borc3", 0.0)))
        
        # Ürünler tablosu için ayarlar
        self.ui.urunlerTableWidget.setColumnCount(4)
        self.ui.urunlerTableWidget.setHorizontalHeaderLabels(["Ürün Adı", "Adet", "Birim Fiyat", "Toplam"])

        # Toplam borcu ve ürünleri hesapla ve ekrana yaz
        self.display_alinan_urunler()
        self.guncelle_toplam_borc()
        
    def display_alinan_urunler(self):
        self.ui.urunlerTableWidget.setRowCount(0)
        tc_no = self.kisi_bilgileri.get("tc_no")
        urunler = self.parent.main_app_ref.get_alinan_urunler(tc_no)
        
        for urun in urunler:
            row_position = self.ui.urunlerTableWidget.rowCount()
            self.ui.urunlerTableWidget.insertRow(row_position)
            self.ui.urunlerTableWidget.setItem(row_position, 0, QTableWidgetItem(urun.get("urun_adi", "")))
            self.ui.urunlerTableWidget.setItem(row_position, 1, QTableWidgetItem(str(urun.get("adet", 0))))
            self.ui.urunlerTableWidget.setItem(row_position, 2, QTableWidgetItem(str(urun.get("fiyat", 0.0))))
            
            toplam = float(urun.get("adet", 0)) * float(urun.get("fiyat", 0.0))
            self.ui.urunlerTableWidget.setItem(row_position, 3, QTableWidgetItem(f"{toplam:.2f}"))
        
        # Tablo doldurulduktan sonra borc1'i güncelle
        self.calculate_and_update_borc1()

    def calculate_and_update_borc1(self):
        total_price = 0.0
        row_count = self.ui.urunlerTableWidget.rowCount()
        for row in range(row_count):
            item = self.ui.urunlerTableWidget.item(row, 3)
            if item and item.text():
                try:
                    total_price += float(item.text())
                except ValueError:
                    continue
        
        # borc1LineEdit'i toplam fiyat ile güncelle
        self.ui.borc1LineEdit.setText(f"{total_price:.2f}")
    
    def urunEkleDialog(self):
        """Ürün ekleme dialogu - QComboBox ve Otomatik Fiyat Desteği eklendi."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Ürün Satışı")
        layout = QVBoxLayout()

        # Ürün Seçimi (ComboBox)
        layout.addWidget(QLabel("Ürün Seçiniz:"))
        self.urun_combo = QtWidgets.QComboBox()
        self.urun_combo.addItem("Lütfen bir ürün seçin...", None)
        
        # Envanterdeki ürünleri yükle
        ilaclar = self.parent.main_app_ref.get_all_ilaclar()
        gubruler = self.parent.main_app_ref.get_all_gubruler()
        
        for i in ilaclar:
            self.urun_combo.addItem(i.get("ilac_adi", "Bilinmeyen İlaç"), i.get("fiyat", 0.0))
        for g in gubruler:
            self.urun_combo.addItem(g.get("gubre_adi", "Bilinmeyen Gübre"), g.get("fiyat", 0.0))
            
        layout.addWidget(self.urun_combo)

        # Adet Girişi
        adet_input = QLineEdit()
        adet_input.setPlaceholderText("Adet")
        adet_input.setText("1")
        layout.addWidget(QLabel("Adet:"))
        layout.addWidget(adet_input)

        # Fiyat Girişi
        fiyat_input = QLineEdit()
        fiyat_input.setPlaceholderText("Birim Fiyat")
        layout.addWidget(QLabel("Birim Fiyat (TL):"))
        layout.addWidget(fiyat_input)

        # OTOMATİK FİYAT GÜNCELLEME SİNYALİ
        def on_product_selection_changed():
            selected_price = self.urun_combo.currentData()
            if selected_price is not None:
                fiyat_input.setText(f"{selected_price:.2f}")

        self.urun_combo.currentIndexChanged.connect(on_product_selection_changed)

        ekle_button = QPushButton("Müşteri Hesabına Ekle")
        layout.addWidget(ekle_button)
        
        dialog.setLayout(layout)
        
        def urunEkle_action():
            urun_adi = self.urun_combo.currentText()
            adet_text = adet_input.text().strip()
            fiyat_text = fiyat_input.text().strip()
            
            if urun_adi == "Lütfen bir ürün seçin..." or not adet_text or not fiyat_text:
                QMessageBox.warning(dialog, "Hata", "Lütfen ürün seçin ve tüm alanları doldurun.")
                return

            try:
                adet = int(adet_text)
                fiyat = float(fiyat_text)
                
                tc_no = self.kisi_bilgileri.get("tc_no")
                success = self.parent.main_app_ref.add_alinan_urun(tc_no, urun_adi, adet, fiyat)

                if success:
                    self.display_alinan_urunler() # Bu fonksiyon borç1'i otomatik güncelleyecek
                    QMessageBox.information(dialog, "Başarılı", f"'{urun_adi}' ürün satışı başarıyla kaydedildi.")
                    dialog.accept()
                else:
                    QMessageBox.warning(dialog, "Hata", "Ürün eklenirken bir veritabanı hatası oluştu.")
            except ValueError:
                QMessageBox.warning(dialog, "Hata", "Adet ve Fiyat alanlarına geçerli sayısal değerler girin.")

        ekle_button.clicked.connect(urunEkle_action)
        dialog.exec_()
        
    def urunSil(self):
        current_row = self.ui.urunlerTableWidget.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Hata", "Lütfen silmek istediğiniz bir ürünü seçin.")
            return

        tc_no = self.kisi_bilgileri.get("tc_no")
        urun_adi_to_delete = self.ui.urunlerTableWidget.item(current_row, 0).text()

        reply = QMessageBox.question(self, 'Silme Onayı',
                                     f"'{urun_adi_to_delete}' adlı ürünü silmek istediğinizden emin misiniz?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            success = self.parent.main_app_ref.remove_alinan_urun(tc_no, urun_adi_to_delete)
            if success:
                self.display_alinan_urunler() # Bu fonksiyon borç1'i otomatik güncelleyecek
                QMessageBox.information(self, "Silme Başarılı", "Ürün başarıyla silindi.")
            else:
                QMessageBox.warning(self, "Hata", "Ürün silinirken bir hata oluştu veya bulunamadı.")
        
    def borclariGuncelle(self):
        try:
            yeni_borc1 = float(self.ui.borc1LineEdit.text())
            yeni_borc2 = float(self.ui.borc2LineEdit.text())
            yeni_borc3 = float(self.ui.borc3LineEdit.text())

            tc_no = self.kisi_bilgileri.get("tc_no")
            
            success = self.parent.main_app_ref.update_all_debts(tc_no, yeni_borc1, yeni_borc2, yeni_borc3)
            
            if success:
                self.guncelle_toplam_borc()
                QMessageBox.information(self, "Başarılı", "Borç bilgileri başarıyla güncellendi.")
            else:
                QMessageBox.warning(self, "Hata", "Borç bilgileri güncellenemedi.")

        except ValueError:
            QMessageBox.warning(self, "Hata", "Lütfen geçerli sayısal değerler girin.")

    def guncelle_toplam_borc(self):
        try:
            toplam_borc = float(self.ui.borc1LineEdit.text()) + float(self.ui.borc2LineEdit.text()) + float(self.ui.borc3LineEdit.text())
            self.ui.toplamLineEdit.setText(str(toplam_borc))
        except ValueError:
            self.ui.toplamLineEdit.setText("Hata")

    def geriDon(self):
        self.close()
        self.parent.show()

# ---

class InsanEklePage(QMainWindow):
    """İnsan Ekleme Sayfasını temsil eden sınıf."""
    def __init__(self, main_app_ref):
        super().__init__()
        # !!! KRİTİK DÜZELTME !!!
        self.ui = uic.loadUi(resource_path("insan_ekle_sayfasi.ui"), self) 
        self.setWindowTitle("İnsan Ekleme Sayfası")
        self.main_app_ref = main_app_ref

        self.ui.geriDonButton.clicked.connect(self.geriDon)
        self.ui.kaydetButton.clicked.connect(self.kaydetInsan)
        self.ui.silButton.clicked.connect(self.silInsan)

        self.ui.kayitliInsanlarTableWidget.setColumnCount(2)
        self.ui.kayitliInsanlarTableWidget.setHorizontalHeaderLabels(["İsim-Soyisim", "T.C."])

        # Yeni bağlantı: Tablodaki hücreye tıklandığında detay sayfasını aç
        self.ui.kayitliInsanlarTableWidget.cellClicked.connect(self.on_person_clicked)

        self.display_people_data()

    def geriDon(self):
        self.close()
        self.main_app_ref.show()

    def display_people_data(self):
        self.ui.kayitliInsanlarTableWidget.setRowCount(0)
        people = self.main_app_ref.get_all_people()
        for person in people:
            row_position = self.ui.kayitliInsanlarTableWidget.rowCount()
            self.ui.kayitliInsanlarTableWidget.insertRow(row_position)
            self.ui.kayitliInsanlarTableWidget.setItem(row_position, 0, QTableWidgetItem(person.get("isim_soyisim", "")))
            self.ui.kayitliInsanlarTableWidget.setItem(row_position, 1, QTableWidgetItem(person.get("tc_no", "")))

    def kaydetInsan(self):
        isim_soyisim = self.ui.isimSoyisimLineEdit.text().strip()
        tc_no = self.ui.tcNoLineEdit.text().strip()

        if not isim_soyisim or not tc_no:
            QMessageBox.warning(self, "Hata", "Lütfen tüm alanları doldurun.")
            return

        success = self.main_app_ref.add_person(isim_soyisim, tc_no)

        if success:
            QMessageBox.information(self, "Kayıt Başarılı", f"'{isim_soyisim}' başarıyla kaydedildi.")
            self.display_people_data()
            self.ui.isimSoyisimLineEdit.clear()
            self.ui.tcNoLineEdit.clear()
            self.ui.isimSoyisimLineEdit.setFocus()
        else:
            QMessageBox.warning(self, "Hata", f"'{isim_soyisim}' zaten kayıtlı veya bir hata oluştu.")

    def silInsan(self):
        current_row = self.ui.kayitliInsanlarTableWidget.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Hata", "Lütfen silmek istediğiniz bir satırı seçin.")
            return

        tc_no_to_delete = self.ui.kayitliInsanlarTableWidget.item(current_row, 1).text()
        person_name_to_delete = self.ui.kayitliInsanlarTableWidget.item(current_row, 0).text()

        reply = QMessageBox.question(self, 'Silme Onayı',
                                     f"'{person_name_to_delete}' adlı kaydı silmek istediğinizden emin misiniz?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            success = self.main_app_ref.remove_person(tc_no_to_delete)
            if success:
                self.display_people_data()
                QMessageBox.information(self, "Silme Başarılı", "Kayıt başarıyla silindi.")
            else:
                QMessageBox.warning(self, "Hata", "Kayıt silinirken bir hata oluştu veya bulunamadı.")
        else:
            QMessageBox.information(self, "İşlem İptal", "Silme işlemi iptal edildi.")

    def on_person_clicked(self, row, column):
        tc_no = self.ui.kayitliInsanlarTableWidget.item(row, 1).text()
        selected_person_data = self.main_app_ref.get_person_by_tc(tc_no)

        if selected_person_data:
            self.hide()
            self.detay_penceresi = KisiDetayPage(self, selected_person_data)
            self.detay_penceresi.show()
        else:
            QMessageBox.warning(self, "Hata", "Kişi bilgileri bulunamadı.")
            
    def closeEvent(self, event):
        self.main_app_ref.show()
        event.accept()

# ---

class KisiBorcPage(QMainWindow):
    """Kişi Borç Sayfasını temsil eden sınıf (3 borç sütunu için güncellendi)."""
    def __init__(self, main_app_ref):
        super().__init__()
        # !!! KRİTİK DÜZELTME !!!
        self.ui = uic.loadUi(resource_path("kisi_borc_sayfasi.ui"), self) 
        self.setWindowTitle("Kişi Borç Sayfası")
        self.main_app_ref = main_app_ref

        self.ui.geriDonButton.clicked.connect(self.geriDon)

        self.ui.borclarTableWidget.setColumnCount(4)
        self.ui.borclarTableWidget.setHorizontalHeaderLabels(["İsim-Soyisim", "Borç 1", "Borç 2", "Borç 3"])

        self.ui.borclarTableWidget.cellClicked.connect(self.on_person_clicked)

        self.display_people_data()

    def geriDon(self):
        self.close()
        self.main_app_ref.show()

    def display_people_data(self):
        self.ui.borclarTableWidget.setRowCount(0)
        people = self.main_app_ref.get_all_people()
        for person in people:
            row_position = self.ui.borclarTableWidget.rowCount()
            self.ui.borclarTableWidget.insertRow(row_position)
            self.ui.borclarTableWidget.setItem(row_position, 0, QTableWidgetItem(person.get("isim_soyisim", "")))
            self.ui.borclarTableWidget.setItem(row_position, 1, QTableWidgetItem(str(person.get("borc1", 0.0))))
            self.ui.borclarTableWidget.setItem(row_position, 2, QTableWidgetItem(str(person.get("borc2", 0.0))))
            self.ui.borclarTableWidget.setItem(row_position, 3, QTableWidgetItem(str(person.get("borc3", 0.0))))
            
    def on_person_clicked(self, row, column):
        if column == 0:
            return

        people_from_db = self.main_app_ref.get_all_people()
        if row < 0 or row >= len(people_from_db):
            return

        selected_person = people_from_db[row]
        person_name = selected_person.get("isim_soyisim", "")
        tc_no = selected_person.get("tc_no", "")
        
        debt_field = f"borc{column}"
        current_debt = selected_person.get(debt_field, 0.0)

        new_debt, ok = QInputDialog.getDouble(self, "Borç Düzenle",
                                             f"{person_name} ({tc_no}) için {debt_field} miktarını girin:",
                                             current_debt, 0.0, 1000000.0, 2)

        if ok:
            success = self.main_app_ref.update_person_debt(tc_no, debt_field, new_debt)
            if success:
                self.display_people_data()
                QMessageBox.information(self, "Borç Güncellendi", f"'{person_name}' adlı kişinin '{debt_field}' borcu {new_debt:.2f} TL olarak güncellendi.")
            else:
                QMessageBox.warning(self, "Hata", "Borç güncellenirken bir hata oluştu veya kişi bulunamadı.")

    def closeEvent(self, event):
        self.main_app_ref.show()
        event.accept()

# ---

class GubreEkraniPage(QMainWindow):
    """Gübre Yönetimi Sayfasını temsil eden sınıf."""
    def __init__(self, main_app_ref):
        super().__init__()
        # !!! KRİTİK DÜZELTME !!!
        self.ui = uic.loadUi(resource_path("gubre_ekrani.ui"), self) 
        self.setWindowTitle("Gübre Yönetimi")
        self.main_app_ref = main_app_ref

        self.ui.geriDonButton.clicked.connect(self.geriDon)
        self.ui.ekleButton.clicked.connect(self.ekleGubre)
        self.ui.silButton.clicked.connect(self.silGubre)

        self.ui.gubrelerTableWidget.setColumnCount(3)
        self.ui.gubrelerTableWidget.setHorizontalHeaderLabels(["Gübre Adı", "Adet", "Fiyat"])

        self.display_gubre_data()

    def geriDon(self):
        self.close()
        self.main_app_ref.show()

    def display_gubre_data(self):
        self.ui.gubrelerTableWidget.setRowCount(0)
        gubruler = self.main_app_ref.get_all_gubruler()
        for gubre in gubruler:
            row_position = self.ui.gubrelerTableWidget.rowCount()
            self.ui.gubrelerTableWidget.insertRow(row_position)
            self.ui.gubrelerTableWidget.setItem(row_position, 0, QTableWidgetItem(gubre.get("gubre_adi", "")))
            self.ui.gubrelerTableWidget.setItem(row_position, 1, QTableWidgetItem(str(gubre.get("adet", 0))))
            self.ui.gubrelerTableWidget.setItem(row_position, 2, QTableWidgetItem(f"{gubre.get('fiyat', 0.0):.2f}"))

    def ekleGubre(self):
        gubre_adi = self.ui.gubreAdiLineEdit.text().strip()
        adet_text = self.ui.adetLineEdit.text().strip()
        fiyat_text = self.ui.fiyatLineEdit.text().strip()

        if not gubre_adi or not adet_text or not fiyat_text:
            QMessageBox.warning(self, "Hata", "Lütfen tüm alanları doldurun.")
            return

        try:
            adet = int(adet_text)
            fiyat = float(fiyat_text)
        except ValueError:
            QMessageBox.warning(self, "Hata", "Adet ve Fiyat alanlarına geçerli sayılar girin.")
            return

        success = self.main_app_ref.add_gubre(gubre_adi, adet, fiyat)
        if success:
            QMessageBox.information(self, "Başarılı", f"'{gubre_adi}' başarıyla kaydedildi.")
            self.display_gubre_data()
            self.ui.gubreAdiLineEdit.clear()
            self.ui.adetLineEdit.clear()
            self.ui.fiyatLineEdit.clear()
            self.ui.gubreAdiLineEdit.setFocus()
        else:
            QMessageBox.warning(self, "Hata", f"'{gubre_adi}' zaten kayıtlı veya bir hata oluştu.")

    def silGubre(self):
        current_row = self.ui.gubrelerTableWidget.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Hata", "Lütfen silmek istediğiniz bir gübreyi seçin.")
            return

        gubre_adi_to_delete = self.ui.gubrelerTableWidget.item(current_row, 0).text()

        reply = QMessageBox.question(self, 'Silme Onayı',
                                     f"'{gubre_adi_to_delete}' adlı gübreyi silmek istediğinizden emin misiniz?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            success = self.main_app_ref.remove_gubre(gubre_adi_to_delete)
            if success:
                self.display_gubre_data()
                QMessageBox.information(self, "Silme Başarılı", "Gübre başarıyla silindi.")
            else:
                QMessageBox.warning(self, "Hata", "Gübre silinirken bir hata oluştu veya bulunamadı.")
            
# ---

class IlacDetayPage(QMainWindow):
    """Seçilen ilacın barkod, adet ve fiyat detaylarını gösteren sayfa."""
    def __init__(self, parent, ilac_adi):
        super().__init__()
        self.parent = parent
        self.main = parent.main_app_ref 
        self.ilac_adi = ilac_adi

        # !!! KRİTİK DÜZELTME !!!
        self.ui = uic.loadUi(resource_path("ilac_detay.ui"), self)
        self.setWindowTitle(f"{ilac_adi} Detay")

        self.ui.ilacAdiLabel.setText(self.ilac_adi) 

        # Tablo kolonları
        self.ui.barkodTableWidget.setColumnCount(3)
        self.ui.barkodTableWidget.setHorizontalHeaderLabels(["Barkod", "Adet", "Fiyat"])

        # Bağlantılar
        self.ui.geriDonButton.clicked.connect(self.geri_don)
        self.ui.yeniBarkodEkleButton.clicked.connect(self.yeni_barkod_ekle)
        self.ui.satButton.clicked.connect(self.satis_yap)

        # İlk veri yükleme
        self.barkodlari_yukle()

    def barkodlari_yukle(self):
        self.ui.barkodTableWidget.setRowCount(0)
        ilaclar = self.main.ilaclar_collection.find({ 
            "ilac_adi": self.ilac_adi,
            "kullanici_adi": self.main.current_user
        })

        for belge in ilaclar:
            row = self.ui.barkodTableWidget.rowCount()
            self.ui.barkodTableWidget.insertRow(row)
            self.ui.barkodTableWidget.setItem(row, 0, QTableWidgetItem(belge.get("barkod_no", "N/A")))
            self.ui.barkodTableWidget.setItem(row, 1, QTableWidgetItem(str(belge.get("adet", 0))))
            self.ui.barkodTableWidget.setItem(row, 2, QTableWidgetItem(f"{belge.get('fiyat', 0.0):.2f}"))

    def satis_yap(self):
        secili = self.ui.barkodTableWidget.currentRow()
        if secili < 0:
            QMessageBox.warning(self, "Hata", "Lütfen bir barkod seçin.")
            return

        barkod = self.ui.barkodTableWidget.item(secili, 0).text() 
        belge = self.main.ilaclar_collection.find_one({ 
            "barkod_no": barkod,
            "kullanici_adi": self.main.current_user
        })
        
        if not belge:
            QMessageBox.critical(self, "Hata", "Barkod bilgisi bulunamadı.")
            return

        if belge.get("adet", 0) <= 0:
            QMessageBox.warning(self, "Hata", "Stok zaten 0!")
            return

        self.main.ilaclar_collection.update_one( 
            {"barkod_no": barkod, "kullanici_adi": self.main.current_user},
            {"$inc": {"adet": -1}}
        )

        QMessageBox.information(self, "Satış", "1 adet düşüldü.")
        self.barkodlari_yukle()
        self.parent.display_ilac_data() 

    def yeni_barkod_ekle(self):
        ilac_bilgisi = self.main.ilaclar_collection.find_one({
            "ilac_adi": self.ilac_adi,
            "kullanici_adi": self.main.current_user
        })
        varsayilan_fiyat = ilac_bilgisi.get("fiyat", 0.0) if ilac_bilgisi else 0.0 

        new_price, ok = QInputDialog.getDouble(self, "Yeni Barkod Fiyatı",
                                             f"'{self.ilac_adi}' ürünü için yeni barkodun fiyatını girin:",
                                             varsayilan_fiyat, 0.0, 1000000.0, 2)
        
        if not ok: return
            
        yeni_barkod = "BRC-" + str(uuid.uuid4())[:8] 
        self.main.ilaclar_collection.insert_one({ 
            "ilac_adi": self.ilac_adi,
            "barkod_no": yeni_barkod,
            "adet": 1,
            "fiyat": new_price,
            "kullanici_adi": self.main.current_user
        })

        QMessageBox.information(self, "Yeni Barkod", f"'{yeni_barkod}' barkodu ile 1 adet yeni ürün eklendi!")
        self.barkodlari_yukle()
        self.parent.display_ilac_data()

    def geri_don(self):
        self.close()
        self.parent.show()
        
    def closeEvent(self, event):
        self.parent.show()
        event.accept()

# ---

class IlacEkraniPage(QMainWindow):
    """İlaç Yönetimi Sayfası."""
    def __init__(self, main_app_ref):
        super().__init__()
        self.ui = uic.loadUi(resource_path("ilac_ekrani.ui"), self)
        self.setWindowTitle("İlaç Yönetimi")
        self.main_app_ref = main_app_ref
        
        self.ui.geriDonButton.clicked.connect(self.geriDon)
        self.ui.ekleButton.clicked.connect(self.ekleIlac)
        self.ui.silButton.clicked.connect(self.silIlac)
        
        if hasattr(self.ui, 'barkodLineEdit'):
            self.ui.barkodLineEdit.returnPressed.connect(self.barkodOkutuldu)
        
        self.ui.ilaclarTableWidget.setColumnCount(4) 
        self.ui.ilaclarTableWidget.setHorizontalHeaderLabels(["Barkod No", "İlaç Adı", "Adet", "Fiyat"])
        self.ui.ilaclarTableWidget.cellClicked.connect(self.ilac_secildi) 
        
        self.display_ilac_data()

    def geriDon(self):
        self.close()
        self.main_app_ref.show()
        
    def display_ilac_data(self):
        self.ui.ilaclarTableWidget.setRowCount(0)
        ilaclar = self.main_app_ref.get_all_ilaclar()
        
        for ilac in ilaclar:
            row_position = self.ui.ilaclarTableWidget.rowCount()
            self.ui.ilaclarTableWidget.insertRow(row_position)
            self.ui.ilaclarTableWidget.setItem(row_position, 0, QTableWidgetItem(ilac.get("barkod_no", "")))
            self.ui.ilaclarTableWidget.setItem(row_position, 1, QTableWidgetItem(ilac.get("ilac_adi", "")))
            self.ui.ilaclarTableWidget.setItem(row_position, 2, QTableWidgetItem(str(ilac.get("adet", 0))))
            self.ui.ilaclarTableWidget.setItem(row_position, 3, QTableWidgetItem(f"{ilac.get('fiyat', 0.0):.2f}"))

    def ekleIlac(self):
        barkod_no = self.ui.barkodNoLineEdit.text().strip() if hasattr(self.ui, 'barkodNoLineEdit') else ""
        ilac_adi = self.ui.ilacAdiLineEdit.text().strip()
        adet_text = self.ui.adetLineEdit.text().strip()
        fiyat_text = self.ui.fiyatLineEdit.text().strip()
        
        if not ilac_adi or not adet_text or not fiyat_text:
            QMessageBox.warning(self, "Hata", "İlaç Adı, Adet ve Fiyat alanları boş bırakılamaz.")
            return

        try:
            adet = int(adet_text)
            fiyat = float(fiyat_text)
        except ValueError:
            QMessageBox.warning(self, "Hata", "Adet ve Fiyat alanlarına geçerli sayılar girin.")
            return
            
        if not barkod_no:
            barkod_no = "TEMP-" + str(uuid.uuid4())[:8] 
            
        success = self.main_app_ref.add_ilac(barkod_no, ilac_adi, adet, fiyat)
        
        if success:
            QMessageBox.information(self, "Başarılı", f"'{ilac_adi}' başarıyla kaydedildi.")
            self.display_ilac_data()
            if hasattr(self.ui, 'barkodNoLineEdit'): self.ui.barkodNoLineEdit.clear()
            self.ui.ilacAdiLineEdit.clear()
            self.ui.adetLineEdit.clear()
            self.ui.fiyatLineEdit.clear()
        else:
            QMessageBox.warning(self, "Hata", f"Barkod '{barkod_no}' zaten kayıtlı olabilir.")


    def silIlac(self):
        current_row = self.ui.ilaclarTableWidget.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Hata", "Lütfen bir ilacı seçin.")
            return

        barkod_no_to_delete = self.ui.ilaclarTableWidget.item(current_row, 0).text() 
        ilac_adi_to_delete = self.ui.ilaclarTableWidget.item(current_row, 1).text()

        reply = QMessageBox.question(self, 'Silme Onayı',
                                     f"'{ilac_adi_to_delete}' silinsin mi?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            if self.main_app_ref.remove_ilac(barkod_no_to_delete):
                self.display_ilac_data()
                QMessageBox.information(self, "Başarılı", "İlaç başarıyla silindi.")
                
    def barkodOkutuldu(self):
        barkod_no = self.ui.barkodLineEdit.text().strip()
        self.ui.barkodLineEdit.clear()
        
        if not barkod_no: return

        ilac_bilgisi = self.main_app_ref.get_ilac_by_barkod(barkod_no)
        if ilac_bilgisi:
            if self.main_app_ref.increment_ilac_adet(barkod_no, 1):
                QMessageBox.information(self, "Başarılı", f"'{ilac_bilgisi.get('ilac_adi')}' 1 adet artırıldı.")
                self.display_ilac_data()
        else:
            QMessageBox.warning(self, "Hata", "Barkod bulunamadı.")
            
    def ilac_secildi(self, row, col):
        ilac_adi = self.ui.ilaclarTableWidget.item(row, 1).text() 
        self.hide()
        self.detaySayfasi = IlacDetayPage(self, ilac_adi)
        self.detaySayfasi.show()
            
    def closeEvent(self, event):
        self.main_app_ref.show()
        event.accept()

# --- ANA UYGULAMA SINIFI ---

class MainApp(QMainWindow):
    """Uygulamanın ana ekranını temsil eden sınıf."""
    def __init__(self):
        super().__init__()
        self.ui = uic.loadUi(resource_path("ana_ekran.ui"), self)
        self.setWindowTitle("Ana Uygulama Ekranı")

        self.client = None
        self.db = None
        self.current_user = None
        
        self.connect_to_mongodb()

        self.ui.insanEkleButton.clicked.connect(self.insanEkle)
        self.ui.ilaclarButton.clicked.connect(self.ilaclar) 
        self.ui.gubrelerButton.clicked.connect(self.gubreler)
        self.ui.kisiBorcButton.clicked.connect(self.kisiBorc)

    def connect_to_mongodb(self):
        uri = "mongodb+srv://ziraat_user:louddL409Zlj8pzn@imran.egpd82x.mongodb.net/?appName=imran" 
        try:
            self.client = MongoClient(uri, server_api=ServerApi('1'))
            self.client.admin.command('ping')
            self.db = self.client['tarim_uygulamasi_db']
            self.people_collection = self.db['kisiler']
            self.users_collection = self.db['kullanicilar']
            self.gubruler_collection = self.db['gubruler']
            self.alinan_urunler_collection = self.db['alinan_urunler']
            self.ilaclar_collection = self.db['ilaclar'] 
        except Exception as e:
            QMessageBox.critical(self, "Bağlantı Hatası", f"Atlas URI veya internet hatası: {e}")

    # YENİ EKLENEN FİYAT FONKSİYONU
    def get_product_price_by_name(self, urun_adi):
        """Ürün ismine göre fiyat getirir."""
        if not self.current_user: return None
        ilac = self.ilaclar_collection.find_one({"ilac_adi": urun_adi, "kullanici_adi": self.current_user})
        if ilac: return ilac.get("fiyat")
        gubre = self.gubruler_collection.find_one({"gubre_adi": urun_adi, "kullanici_adi": self.current_user})
        if gubre: return gubre.get("fiyat")
        return None

    def set_current_user(self, username):
        self.current_user = username

    def add_person(self, name, tc):
        existing_person = self.people_collection.find_one({"tc_no": tc, "kullanici_adi": self.current_user})
        if existing_person: return False
        person_data = {
            "isim_soyisim": name, "tc_no": tc, "borc1": 0.0, "borc2": 0.0, "borc3": 0.0, "kullanici_adi": self.current_user
        }
        self.people_collection.insert_one(person_data)
        return True

    def remove_person(self, tc):
        self.alinan_urunler_collection.delete_many({"tc_no": tc, "kullanici_adi": self.current_user})
        result = self.people_collection.delete_one({"tc_no": tc, "kullanici_adi": self.current_user})
        return result.deleted_count > 0

    def update_person_debt(self, tc, debt_field, new_debt):
        result = self.people_collection.update_one(
            {"tc_no": tc, "kullanici_adi": self.current_user},
            {"$set": {debt_field: new_debt}}
        )
        return result.modified_count > 0

    def update_all_debts(self, tc, borc1, borc2, borc3):
        result = self.people_collection.update_one(
            {"tc_no": tc, "kullanici_adi": self.current_user},
            {"$set": {"borc1": borc1, "borc2": borc2, "borc3": borc3}}
        )
        return result.modified_count > 0
            
    def get_all_people(self):
        return list(self.people_collection.find({"kullanici_adi": self.current_user}))

    def get_person_by_tc(self, tc_no):
        return self.people_collection.find_one({"tc_no": tc_no, "kullanici_adi": self.current_user})
    
    def add_alinan_urun(self, tc_no, urun_adi, adet, fiyat):
        urun_data = {
            "tc_no": tc_no, "kullanici_adi": self.current_user, "urun_adi": urun_adi,
            "adet": adet, "fiyat": fiyat, "timestamp": datetime.datetime.now()
        }
        self.alinan_urunler_collection.insert_one(urun_data)
        return True

    def remove_alinan_urun(self, tc_no, urun_adi):
        result = self.alinan_urunler_collection.delete_one({
            "tc_no": tc_no, "kullanici_adi": self.current_user, "urun_adi": urun_adi
        })
        return result.deleted_count > 0

    def get_alinan_urunler(self, tc_no):
        return list(self.alinan_urunler_collection.find({"tc_no": tc_no, "kullanici_adi": self.current_user}))

    def add_gubre(self, gubre_adi, adet, fiyat):
        if self.gubruler_collection.find_one({"gubre_adi": gubre_adi, "kullanici_adi": self.current_user}): return False
        self.gubruler_collection.insert_one({
            "gubre_adi": gubre_adi, "adet": adet, "fiyat": fiyat, "kullanici_adi": self.current_user
        })
        return True

    def remove_gubre(self, gubre_adi):
        result = self.gubruler_collection.delete_one({"gubre_adi": gubre_adi, "kullanici_adi": self.current_user})
        return result.deleted_count > 0

    def get_all_gubruler(self):
        return list(self.gubruler_collection.find({"kullanici_adi": self.current_user}))
            
    def add_ilac(self, barkod_no, ilac_adi, adet, fiyat):
        if self.ilaclar_collection.find_one({"barkod_no": barkod_no, "kullanici_adi": self.current_user}): return False
        self.ilaclar_collection.insert_one({
            "barkod_no": barkod_no, "ilac_adi": ilac_adi, "adet": adet, "fiyat": fiyat, "kullanici_adi": self.current_user
        })
        return True

    def remove_ilac(self, barkod_no):
        result = self.ilaclar_collection.delete_one({"barkod_no": barkod_no, "kullanici_adi": self.current_user})
        return result.deleted_count > 0

    def get_all_ilaclar(self):
        return list(self.ilaclar_collection.find({"kullanici_adi": self.current_user}))

    def get_ilac_by_barkod(self, barkod_no):
        return self.ilaclar_collection.find_one({"barkod_no": barkod_no, "kullanici_adi": self.current_user})
            
    def increment_ilac_adet(self, barkod_no, miktar):
        result = self.ilaclar_collection.update_one(
            {"barkod_no": barkod_no, "kullanici_adi": self.current_user},
            {"$inc": {"adet": miktar}}
        )
        return result.modified_count > 0
            
    def insanEkle(self):
        self.hide()
        self.insan_ekle_window = InsanEklePage(self)
        self.insan_ekle_window.show()

    def ilaclar(self):
        self.hide()
        self.ilac_ekrani_window = IlacEkraniPage(self)
        self.ilac_ekrani_window.show()

    def gubreler(self):
        self.hide()
        self.gubre_ekrani_window = GubreEkraniPage(self)
        self.gubre_ekrani_window.show()

    def kisiBorc(self):
        self.hide()
        self.kisi_borc_window = KisiBorcPage(self)
        self.kisi_borc_window.show()

    def closeEvent(self, event):
        if self.client: self.client.close()
        event.accept()

# --- GİRİŞ UYGULAMASI SINIFI ---

class LoginApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = uic.loadUi(resource_path("login_ekrani.ui"), self)
        self.setWindowTitle("Giriş Ekranı")
        self.main_app_window = MainApp()
        self.ui.girisyappushButton.clicked.connect(self.girisKontrol)
        self.ui.kayit_olpushButton.clicked.connect(self.kayitOl)

    def girisKontrol(self):
        kullanici_adi = self.ui.kullaniciadilineEdit.text()
        sifre = self.ui.sifrelineEdit.text()
        hashed_sifre = hash_password(sifre)
        user = self.main_app_window.users_collection.find_one({"kullanici_adi": kullanici_adi, "sifre": hashed_sifre})
        
        if user:
            QMessageBox.information(self, "Başarılı", "Giriş başarılı!")
            self.main_app_window.set_current_user(kullanici_adi)
            self.close()
            self.main_app_window.show()
        else:
            QMessageBox.warning(self, "Hata", "Kullanıcı adı veya şifre yanlış!")
            
    def kayitOl(self):
        self.kayit_penceresi = KayitPenceresi(self.main_app_window.users_collection)
        self.kayit_penceresi.show()

# --- UYGULAMA BAŞLANGICI ---

if __name__ == "__main__":
    app = QApplication(sys.argv)
    login_window = LoginApp()
    login_window.show()
    sys.exit(app.exec_())