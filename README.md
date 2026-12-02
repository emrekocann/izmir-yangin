# İzmir Orman Yangını Risk Haritası

İzmir afet serisinin ikinci çalışması. İlki: [İzmir sel senaryosu](https://github.com/emrekocann/izmir-sel-senaryosu).

**Canlı harita:** https://emrekocann.github.io/izmir-yangin/

**Sorduğu soru:** İzmir'de bir sonraki orman yangını hangi bölgelerde daha olası ve o bölgelerde kaç bina ve kaç kişi yaşıyor?

## Neden önemli

İzmir'de yangın artık yalnız ormanın sorunu değil. Ormanla yerleşimin iç içe olduğu bölgelerde evler ve insanlar doğrudan tehlikede. Yangın şeridi, ot temizliği, su noktası ve tahliye planı her yere aynı anda yapılamaz. Bu harita **"önce nereye?"** sorusuna açık veriyle, herkesin tekrar üretebileceği bir cevap vermeyi amaçlıyor.

## Ne yapmıyor

- **Yangının ne zaman çıkacağını söylemez.** Günlük yangın tehlikesi EFFIS ve OGM tarafından zaten yayımlanıyor.
- **Yangının nasıl yayılacağını simüle etmez.**
- **Yangını anlık tespit etmez.**
- **Yangının sebebini bulmaz.**
- **Resmî risk haritalarının yerine geçmez.** Açık veriyle yapılmış bağımsız bir ikinci görüştür.

Orman yangınıyla mücadele OGM'nin sorumluluğundadır. AFAD koordinasyon ve tahliyeden, İBB İtfaiyesi yerleşim alanlarından sorumludur.

## Yöntem

1. **Geçmiş yangınlar:** EFFIS'in uydu ile haritaladığı yanan alanlar (2017–2025). Tarla yangınları ayıklanır, yalnız ormanda, makilikte ve diğer doğal örtüde çıkan yangınlar alınır.
2. **Risk modeli:** Ege'nin 8 ili 100 m'lik karelere bölünür. Her kare için arazi (eğim, bakı, yükseklik), bitki örtüsü, iklim, insan erişimi (yola ve yerleşime uzaklık) ve yangın öncesi yaz yeşilliği hazırlanır. Model, geçmişte yanan karelerin ortak özelliklerini öğrenir.
   - Yalnız ormanlık, makilik ve çayırlık kareler (Ege'de yaklaşık 60 bin km²) modele girer. Tarla ve yerleşim dışarıda kalır, çünkü etiketler yalnız doğal örtü yangınlarından geliyor.
   - Model, lojistik regresyon ile sade bir LightGBM'in ortalamasıdır. Seçim yalnız mekânsal blok doğrulamayla yapıldı (aşağıda).
   - Her kare için "riski en çok ne artırıyor?" sorusu yanıtlanır: arazi, örtü, iklim, insan erişimi ya da yeşillik (LightGBM'de SHAP, lojistik regresyonda katsayı katkısı).
3. **Dürüst doğrulama:**
   - **Mekânsal blok doğrulama:** model, hiç görmediği bölgelerde sınanır. Yan yana kareler birbirine benzediği için rastgele ayırmak başarıyı yapay olarak şişirir.
   - **Zamansal test:** 2019–2023 ile eğitilir, 2024–2025 yangınlarıyla sınanır.
4. **Etki:** Yüksek riskli alanlarda kalan bina ve nüfus, ilçe bazında.

## Web haritası

`docs/` klasöründeki site (GitHub Pages ile yayımlanabilir; sunucu gerekmez), İzmir sel senaryosu sitesiyle aynı düzende, Türkçe ve İngilizce:

- **Risk:** güncel risk haritası. Bir yere tıklayınca o 100 m'lik karenin İzmir içindeki ve Ege genelindeki sırası, ve riski en çok neyin artırdığı görünür. Geçmiş yangınlar açılıp kapatılabilir.
- **Etki:** riskli alana 200 m ya da 500 m yakın oturan kişi ve bina, ilçe ilçe.
- **Sınama:** model yalnız 2019–2023 ile eğitildiğinde ne çizdiği ve 2024 ya da 2025'te gerçekten nerelerin yandığı, üst üste. Güncel haritada 2024–25 yangınları düşük riskli görünür (yakıt yandı), bu yüzden sınama ayrı haritayla gösterilir.

Yerelde açmak için:

```bash
python -m http.server 8000 -d docs
```

## Veri

| Veri | Kaynak | Kullanım |
|---|---|---|
| Yanan alan sınırları | EFFIS (Copernicus) | Eğitim etiketi |
| Aktif yangın noktaları | NASA FIRMS (MODIS, VIIRS) | Doğrulama |
| Uydu görüntüsü | Sentinel-2 L2A (AWS Earth Search) | Yangın öncesi yaz yeşilliği (NDVI) |
| Arazi örtüsü | ESA WorldCover | Yakıt türü |
| Yükseklik | Copernicus DEM | Eğim, bakı |
| İklim | CHELSA v2.1 | Sıcaklık, yağış, kuruluk, rüzgâr |
| Yol, yerleşim, elektrik hattı | OpenStreetMap | İnsan erişimi |
| Bina | Microsoft Global ML Building Footprints | Etki |
| Nüfus | WorldPop 2025 (100 m) | Etki |
| İlçe sınırları | TKGM (İzmir sel senaryosu projesinden) | Etki |

### Yangın envanteri (Ege, doğal bitki örtüsü)

| Yıl | Ege (adet) | Ege (ha) | ≥30 ha | İzmir (adet) | İzmir (ha) |
|---|---|---|---|---|---|
| 2017 | 16 | 5.049 | 16 | 5 | 3.019 |
| 2018 | 14 | 1.200 | 12 | 4 | 276 |
| 2019 | 31 | 10.765 | 27 | 10 | 7.445 |
| 2020 | 63 | 8.302 | 28 | 22 | 3.486 |
| 2021 | 70 | 62.601 | 37 | 21 | 962 |
| 2022 | 46 | 8.189 | 17 | 20 | 1.221 |
| 2023 | 58 | 4.694 | 28 | 25 | 2.792 |
| 2024 | 232 | 27.110 | 96 | 83 | 8.668 |
| 2025 | 206 | 45.452 | 79 | 80 | 28.484 |

EFFIS 2020'den sonra küçük yangınları da haritalamaya başlıyor ve 2024'te bu sayı sıçrıyor. Yani yıllar arasındaki artışın bir kısmı gözlem değişikliğinden kaynaklanıyor. Bu yüzden eğitimde **30 hektar ve üstü** yangınlar esas alınır.

### Özellik katmanları (100 m, Ege'nin 8 ili, 8,9 milyon hücre)

| Grup | Katman | Kaynak |
|---|---|---|
| Arazi | yükseklik, eğim, güneye bakma, çevresine göre yükselti (sırt/vadi) | Copernicus DEM GLO-90 |
| Örtü | ağaç, çalı/maki, çayır, tarım, yapı payı (%) | ESA WorldCover 2020 |
| İklim | yaz en yüksek sıcaklığı, yıllık yağış, yaz yağışı, en kuru ay, rüzgâr | CHELSA v2.1 (1981–2010) |
| İnsan | araç yoluna, toprak yola, elektrik hattına, yerleşime, tarıma uzaklık | OpenStreetMap, WorldCover |
| Yeşillik | her yıl için Haziran–Eylül yeşillik (NDVI), 2018–2025 | Sentinel-2 |

İlk kontrolde (30 ha ve üstü yangınlar), yanan alanlar yanmayanlara göre şöyle:
- çok daha ağaçlık (medyan %82'ye karşı %13),
- daha dik (12° ile 7°),
- daha alçak (410 m ile 830 m),
- yazı daha kurak (yaz yağışı 22 mm ile 45 mm),
- elektrik hatlarına daha yakın (3,9 km ile 4,8 km).

### Yangın öncesi yeşillik

Her yıl için yazın bulutsuz Sentinel-2 görüntülerinden (her uydu geçişinden en iyi 3 görüntü) yeşillik değeri (NDVI) hesaplanır. Bulut ve gölge çıkarılır, kalan görüntülerin ortancası alınır. Bir yılın yangını, **bir önceki yazın** yeşilliğiyle eşleştirilir. Böylece model yangından sonraki yanık izini değil, yangından önceki bitki örtüsünü görür.

Kontrol (30 ha ve üstü yangınlar, yalnız doğal örtülü kareler): yanan yerler her yıl bir önceki yaz daha yeşildi, yani daha çok yanıcı bitki vardı.

| Yangın yılı | Yanan (önceki yaz NDVI) | Yanmayan doğal alan |
|---|---|---|
| 2019 | 0,63 | 0,48 |
| 2020 | 0,54 | 0,47 |
| 2021 | 0,63 | 0,46 |
| 2022 | 0,55 | 0,44 |
| 2023 | 0,52 | 0,45 |
| 2024 | 0,51 | 0,48 |
| 2025 | 0,48 | 0,45 |

Sentinel-2'nin yeniden işlenmiş arşivi 2018'de başlar. Bu yüzden eğitimde 2019–2023 yangınları kullanılır (137 yangın), 2024–2025 yangınları test için ayrılır.

## Model sonuçları

Başarı tek bir soruyla ölçülür: **haritanın en riskli %10'luk alanı, yanan alanın yüzde kaçını içeriyor?** Rastgele bir harita %10 verir.

### Mekânsal blok doğrulama (2019–2023, 128 yangın)

Model, hiç görmediği 10 km'lik bloklarda sınanır. Bir yangının bütün kareleri aynı bloğa düşer. Blok boyu, model hatalarının birbirine benzediği uzaklıktan (yaklaşık 3 km, yani bir yangın boyu) seçildi. Sonucun bloğa bağlı olmadığını görmek için 25 ve 50 km ile de sınandı.

| Bölme | Lojistik regresyon | LightGBM | Birleşik (kullanılan) |
|---|---|---|---|
| 10 km blok | %46 | %47 | **%50** |
| 25 km blok | %43 | %44 | **%47** |
| 50 km blok | %42 | %35 | **%42** |
| Rastgele bölme (yanıltıcı) | %51 | %58 | %57 |

Rastgele bölmede sonuç şişer: yan yana kareler hem eğitimde hem sınavda olduğu için model ezberlediğini "bilir". Blok büyüdükçe, yani model daha uzak bölgelerde sınandıkça, karmaşık LightGBM daha çok düşer. Yalnız 128 yangın olduğu için sade model daha iyi genelleşiyor. İkisinin ortalaması her durumda en iyi ya da en iyiye eşit.

### Zamansal test: 2019–2023 ile eğit, 2024–2025'i bekle

| | 2024 (96 yangın) | 2025 (79 yangın) |
|---|---|---|
| Ege'nin en riskli %10'u, yanan alanın | %23 | %56 |
| Ege'nin en riskli %20'si | %37 | %65 |
| İzmir'in en riskli %10'u, İzmir'de yanan alanın | %21 | %42 |
| İzmir'in en riskli %20'si | %34 | %67 |
| Karşılaştırma: yalnız "en ağaçlık %10" | %11 | %10 |

- **İzmir yangınlarını iyi tahmin ediyor.** Ege ölçeğindeki en riskli %10, İzmir'de yanan alanın 2024'te %53'ünü, 2025'te %83'ünü içeriyordu.
- **İç bölgedeki yangınları kaçırıyor.** Manisa, Uşak, Denizli ve Kütahya'daki yangınların çoğu düşük riskli görünüyor (yakalama %0–9). Model Ege ölçeğinde özellikle kıyı kuşağını riskli buluyor. İç bölgedeki yangınların kendine özgü nedenleri bu veriyle yeterince ayırt edilemiyor.
- **2024 zayıf, 2025 güçlü.** 2025'te alanın çoğunu kıyıya yakın büyük İzmir yangınları oluşturuyordu; 2024'te ise en büyük yangın Manisa'nın iç kesimindeydi.
- **İzmir'in kendi içinde sıralama daha zor, ama işe yarıyor.** Rastgele seçim %10 verirdi, model 2–4 katını buluyor.

### Riski ne belirliyor?

Önem sırası (modelin kararına ortalama katkı): yükseklik %17, en kuru ayın kuruluğu %14, yangın öncesi yeşillik %13, ağaçlık payı %11, yağış %9, yaz sıcaklığı %9. Yola, yerleşime ve elektrik hattına uzaklığın toplam katkısı %9 civarında.

En riskli %10'luk alanın %83'ünde riski en çok artıran grup arazi oluyor. Burada arazi pratikte **alçak, kıyıya yakın tepeler** anlamına geliyor: Ege kıyısının yazı sıcak ve kurak, çam ve makiyle kaplı kuşağı. Bu özellikler birbirine bağlı olduğu için tek tek etkileri ayrıştırılamaz. Örneğin yükseklik ile sıcaklık, ağaçlık ile yeşillik birlikte değişir.

**Yeşillik yılla değişir.** Güncel harita 2025 yazının yeşilliğiyle üretildi. 2024–2025'te yanan alanlar bu yüzden şimdi düşük riskli görünür, çünkü yanacak bitki büyük ölçüde gitti.

### Çıktılar

- `veri/sonuc/risk_yuzdelik.tif`: Ege'nin doğal örtülü alanı içinde risk sırası (0–99; 90 ve üstü en riskli %10).
- `veri/sonuc/risk_il_ici.tif`: aynı sıra, her ilin kendi içinde. İzmir haritası bunu kullanır.
- `veri/sonuc/risk_sinama_2024.tif`, `risk_sinama_2025.tif`: yalnız 2019–2023 ile eğitilmiş modelin o yıldan önceki haritası (sınama için).
- `veri/sonuc/risk_neden.tif`: her karede riski en çok artıran grup (0 arazi, 1 örtü, 2 iklim, 3 insan, 4 yeşillik).
- `veri/sonuc/model_sonuc.json`: bütün doğrulama sayıları, variogram ve önemler.

## Etki: riskli alanın yanında kim yaşıyor?

Risk yalnız ormanlık, makilik ve çayırlık kareler için hesaplanır; evler çoğunlukla bu alanların kenarındadır. Bu yüzden etki şöyle ölçülür: **İzmir'in en riskli %10'luk doğal alanına (860 km²) 200 m'den yakın bina ve kişi.** Yangın evlere çoğunlukla rüzgârın taşıdığı kıvılcımla ulaşır. Karşılaştırma için 500 m de verilmiştir.

| Uzaklık | Bina | İzmir'deki binaların | Kişi | İzmir nüfusunun |
|---|---|---|---|---|
| En riskli alanın içinde | 8.751 | %0,9 | 14.617 | %0,3 |
| 200 m içinde | **90.713** | %9,7 | **142.402** | %3,1 |
| 500 m içinde | 284.750 | %30,4 | 714.179 | %15,7 |

En çok etkilenen ilçeler (200 m içinde, kişi sayısına göre):

| İlçe | Kişi | Bina | İlçe nüfusunun payı | En riskli doğal alan (km²) |
|---|---|---|---|---|
| Urla | 17.818 | 16.736 | %23,7 | 219 |
| Aliağa | 16.228 | 8.452 | %15,1 | 74 |
| Menemen | 13.240 | 4.586 | %6,4 | 34 |
| Çiğli | 12.164 | 1.360 | %5,5 | 10 |
| Çeşme | 8.959 | 11.595 | %18,1 | 89 |
| Seferihisar | 8.778 | 8.131 | %15,7 | 44 |
| Dikili | 7.692 | 8.758 | %15,5 | 69 |
| Foça | 7.156 | 6.649 | %20,0 | 66 |
| Bergama | 6.317 | 5.759 | %6,0 | 40 |
| Menderes | 4.298 | 4.404 | %3,9 | 40 |

Bütün ilçeler: `veri/sonuc/etki_ilce.csv` (içinde, 200 m ve 500 m).

- **Urla, Çeşme, Foça, Seferihisar ve Dikili'de nüfusun %15–24'ü riskli alanın hemen yanında yaşıyor.** Bu ilçelerde riskli doğal alan ile yerleşim iç içe.
- **Yazın bu sayı çok daha yüksek.** Nüfus verisi orada yaşayanları sayar. Çeşme, Urla, Karaburun ve Seferihisar'daki yazlıklarda 1000 kişiye 600–1300 bina düşüyor (kent merkezinde 35–115). Yangın mevsimi ise tam bu yazlıkların dolu olduğu aylar.
- **Kent merkezinde sayı küçük ama yoğun.** Buca, Konak, Karşıyaka gibi ilçelerde riskli alan birkaç küçük yeşil yamaçtan ibaret, ama çevresi sık yerleşim olduğu için her birinde birkaç bin kişi var.

### Bilinen sınırlılıklar

- **Örtü haritası 2020 tarihli.** 2017–2019'da yanan ormanlar bu haritada çalı ya da çayır görünebilir. 2024–2025 zamansal testi bundan etkilenmez.
- **WorldCover makiyi az gösteriyor.** Çalı ve maki Ege'nin yalnız %4'ü olarak görünüyor; Akdeniz makisinin çoğu "ağaç" ya da "çayır" diye sınıflanmış.
- **OSM'de elektrik hatları eksik.** Çoğunlukla büyük iletim hatları haritalanmış, köy dağıtım hatları büyük ölçüde yok.
- **OSM bugünü gösterir.** Yangından sonra açılan yollar da haritada olabilir.
- **İklim uzun dönem ortalamasıdır** (1981–2010). O günkü hava değil, yerin iklim karakteri ölçülür.
- **Az yangın.** Eğitimde 30 ha ve üstü 128 yangın var. Bu yüzden model sade tutuldu ve büyük yangınlar eğitime baskın çıkmasın diye her yangının ağırlığı eşitlendi (yangın başına en çok 300 kare).
- **Model yeri gösterir, sebebi değil.** Yangınların çoğu insan kaynaklı, ama kayıtlarda sebep yok. Yola ve yerleşime yakınlık ancak dolaylı bir gösterge.
- **Bina sayısı OSM'den değil.** OpenStreetMap İzmir'de çok eksik: bazı ilçelerde 1000 kişiye yalnız 10–15 bina haritalanmış. Bu yüzden uydu görüntüsünden çıkarılmış Microsoft bina izleri kullanıldı (İzmir'de yaklaşık 937 bin bina).
- **Nüfus bir tahmindir.** WorldPop, ilçe nüfusunu bina izlerine dağıtır; İzmir toplamı (4,56 milyon) TÜİK 2023 ile uyumlu. Yazlık nüfus sayılmaz.
- **"En riskli %10" İzmir'in kendi içinde bir sıradır.** Bu çizginin dışında kalan alanlar güvenli demek değildir.
- **2022 yeşilliği eski arşivden.** Yeniden işlenmiş arşivde 2022 yazı yok; bu yıl eski Sentinel-2 arşivinden alınır. O arşivde piksel değerleri farklı ölçekte saklandığı için düzeltme uygulanır (betikler/08_ndvi.py).

## Çalıştırma

```bash
python -m venv venv && venv/bin/pip install -r requirements.txt
cd betikler
../venv/bin/python 01_indir.py     # EFFIS + FIRMS (~45 MB); eksik/kesik dosyaları onarır
../venv/bin/python 02_envanter.py  # Ege yangın envanteri
../venv/bin/python 03_izgara.py    # 100 m ızgara
../venv/bin/python 04_arazi.py     # DEM (~150 MB)
../venv/bin/python 05_ortu.py      # WorldCover (~660 MB)
../venv/bin/python 06_iklim.py     # CHELSA; yalnız Ege penceresi okunur (~10 dk)
../venv/bin/python 07_insan.py     # OSM Türkiye (~650 MB); 05'ten sonra çalışır
../venv/bin/python 08_ndvi.py      # Sentinel-2 yaz yeşilliği 2018–2025 (yıl başına ~30–60 dk); yarıda kalırsa kaldığı yerden sürer
../venv/bin/python 09_model.py     # model, doğrulama, risk haritası (~3 dk, 8 GB bellek yeter)
../venv/bin/python 10_etki.py      # bina (Microsoft, ~220 MB) ve nüfus (WorldPop, ~77 MB) ile ilçe etkisi
../venv/bin/python 11_web.py       # docs/veri/: web haritasının görüntüleri ve GeoJSON'ları
```

## Durum

- [x] Yangın envanteri (EFFIS + FIRMS)
- [x] Özellik katmanları (100 m ızgara)
- [x] Uydu yeşillik katmanı (Sentinel-2, yangın öncesi yaz)
- [x] Model ve doğrulama
- [x] Etki analizi (bina, nüfus)
- [x] Web haritası
