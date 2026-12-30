# TermoScan – Termal Hotspot Tespiti

**Proje:** Derin Öğrenme ve Görüntü İşleme ile Endüstriyel Ekipmanlarda Termal Hotspot Tespiti
**Hazırlayan:** Sabri Baz · Fırat Üniversitesi, Yazılım Mühendisliği

Elektrik panosu ve bağlantı noktalarının termal görüntülerinde sıcak noktaları YOLO11 ile bulur, çevresine göre sıcaklık farkını (ΔT) OpenCV ve NumPy ile hesaplar, NETA MTS aralıklarına göre derecelendirir ve sonuçları bir web panelinde gösterir.

## 1. Veri seti

Veri seti **internetten alınmıştır**, tarafımca oluşturulmamıştır. Bu nedenle depoya eklenmemiştir. Beş açık veri seti Roboflow Universe'ten YOLO biçiminde, artırma uygulanmamış sürümleriyle indirilmiştir. Lisans: CC BY 4.0.

| Kısa ad | Bağlantı (URL) | Görüntü | Etiketler | Kullanımı |
|---|---|---|---|---|
| iman | https://universe.roboflow.com/iman-kkvpk/hotspot-zlsch | 1.696 | red hot spot | **Ana modelin veri seti** |
| elecfault | https://universe.roboflow.com/cv-projects-h2lbi/elecric-fault | 1.719 | 6 sınıf | Karma deney, genelleme, faz dengesizliği testi |
| flir | https://universe.roboflow.com/thermaldetector/thermalhotspotdetection | 147 | hotspot | Karma deney, genelleme |
| azazd | https://universe.roboflow.com/obj-detection-pi-test-1/thermal-electrical-azazd | 296 | abnormal, normal | Karma deney, genelleme |
| rzjxt | https://universe.roboflow.com/jungaiproject/thermal-electrical-rzjxt | 226 | abnormal | Karma deney, genelleme |
| **Toplam** | | **4.084** | 6.265 kutu | |

(`elecric-fault` yazımı, veri setinin Roboflow'daki özgün adıdır.)

**İçerik:** Pano, sigorta, klemens ve kablo bağlantılarının renk paletli termal görüntüleri. Etiketler sıcak bölgeyi çevreleyen kutulardır ve veri setleriyle birlikte hazır gelmiştir. Görüntüler radyometrik değildir, yani piksel başına °C bilgisi içermez.

**Yapılan işlemler**

1. Tüm sıcak nokta etiketleri tek sınıfta (`hotspot`) birleştirildi; elecfault'taki faz dengesizliği sınıfı ayrı test için ayrıldı.
2. Birebir kopyalar MD5, benzer kopyalar algısal özet (pHash, Hamming ≤ 6) ile bulundu: 4.084 → 2.787 özgün görüntü.
3. Aynalanmış ve döndürülmüş kopyalar kontrol edildi. Aynı kopya grubundaki görüntüler aynı bölmeye konuldu.
4. Ana model, etiketleme tarzı tutarlı olan iman setinin temizlenmiş 1.462 görüntüsüyle geliştirildi.

| Bölme (ana model) | Görüntü |
|---|---|
| Eğitim | 1.027 |
| Doğrulama | 296 |
| Test | 139 |

## 2. Deponun içeriği

```
├─ README.md
├─ app.py                     panelin giriş noktası
├─ baslat.bat                 Windows'ta kurulum ve başlatma
├─ requirements.txt           gerekli kütüphaneler
├─ core/
│  ├─ termal_klasik.py        görüntü işleme: palet → sıcaklık, filtre, Otsu, kontur, ΔT, NETA
│  ├─ analiz.py               model yükleme, YOLO + ΔT analizi, çizim
│  ├─ veritabani.py           SQLite kayıtları
│  ├─ rapor.py                HTML inceleme raporu
│  ├─ ozet.py                 isteğe bağlı yapay zekâ özeti
│  ├─ arayuz.py               ortak arayüz parçaları
│  └─ ayarlar.py              yollar ve varsayılan ayarlar
├─ sayfalar/                  panelin altı sayfası
├─ models/model.pt            eğitilmiş YOLO11s modeli
├─ defterler/                 Google Colab defterleri (çıktılarıyla)
│  ├─ 01_veri_hazirlama.ipynb           indirme, envanter, kopya ayıklama, birleştirme
│  ├─ 04_iman_egitim.ipynb              ana modelin eğitimi ve testi
│  ├─ 05_klasik_karsilastirma.ipynb     klasik yöntem, YOLO ve hibrit karşılaştırması
│  ├─ 09_map_iyilestirme.ipynb          beş katlı model denemesi (v4)
│  └─ 10_etiket_mi_kamera_mi.ipynb      etiket ve kamera etkisi deneyi
├─ sonuclar/                  test sonuç tabloları ve grafik
├─ ornekler/hotspot/          boş; istenirse örnek görüntü konur
└─ data/                      veritabanı ilk açılışta burada oluşur
```

## 3. Çalıştırma

**Gereksinim:** Python 3.10–3.12. İlk kurulum için internet gerekir. Ekran kartı gerekmez.

**Kodu alın:** `git clone https://github.com/sabri-baz/termoscan.git`

**Windows:** `baslat.bat` dosyasına çift tıklayın. İlk açılışta kütüphaneleri kendisi kurar, birkaç dakika sürebilir.

**Elle:**

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` açılır. **Termal analiz** sayfasına bir termal görüntü (JPG, PNG, BMP), **Video analizi** sayfasına bir termal video yükleyin. Deneme görüntüsü için 1. bölümdeki bağlantılar kullanılabilir.

Colab defterlerini yeniden çalıştırmak için verilerin indirilip Google Drive'da `termal_proje` klasörüne konması ve Roboflow anahtarının Colab Secrets'a `ROBOFLOW_API_KEY` adıyla eklenmesi gerekir. Kodda anahtar yoktur.

## 4. Sonuçlar (139 test görüntüsü)

| Yöntem | mAP@0.5 | İsabet duyarlılık | İsabet kesinlik | İsabet F1 |
|---|---|---|---|---|
| Klasik görüntü işleme | 0,046 | 0,722 | 0,438 | 0,545 |
| YOLO11s | 0,634 | 0,914 | 0,792 | 0,849 |

Klasik yöntemin mAP değeri 05 defterindeki AP50 fonksiyonuyla ölçülmüştür; aynı fonksiyon YOLO için 0,641 verir.

**Sınırlılıklar:** Model farklı kameralarda sıcak noktaların yaklaşık yarısını kaçırmaktadır; yeni bir tesiste yeniden eğitim gerekir. °C değerleri ölçüm değil, renk skalasından kestirimdir.

## 5. Kullanılan teknolojiler

Python, Ultralytics YOLO11 (PyTorch), OpenCV, NumPy, pandas, Streamlit, Altair, SQLite, Google Colab, Roboflow
