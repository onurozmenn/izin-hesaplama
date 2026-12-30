# İzin Planlayıcı

Resmi tatilleri ve hafta sonlarını birleştirerek izin günlerini planlayan Türkçe web uygulaması. Önerilen tüm izin tarihleri haftanın günüyle birlikte gösterilir.

## Web uygulamasını çalıştırma

```bash
pip install -r requirements.txt
python app.py
```

Tarayıcıda [http://127.0.0.1:8000](http://127.0.0.1:8000) adresini açın. Yılı, izin bütçenizi ve cuma günlerinin çift sayılıp sayılmayacağını seçerek planınızı oluşturun. Sunucuyu `Ctrl+C` ile durdurabilirsiniz.

Web sürümü sunucuya ihtiyaç duymadan tarayıcıda da çalışır. GitHub Pages dağıtımı için `.github/workflows/pages.yml` iş akışı `web/` klasörünü yayınlar. 2027 dini bayram tarihleri Diyanet takviminden alınır; diğer yıllar için Hicrî takvim hesabı tahminidir.

Yayın adresi: [https://onurozmenn.github.io/izin-hesaplama/](https://onurozmenn.github.io/izin-hesaplama/)

## Komut satırından çalıştırma

```bash
python main.py
```

Uygulama, izin alınacak günleri haftanın günüyle, izin gerektirmeyen tatil dönemlerini ve toplam tatil günü sayısını listeler.

> Resmi tatil tarihleri hesaplamaya dayalı tahminlerdir; güncel resmi duyuruları ayrıca kontrol edin.

## Lisans

Bu proje MIT lisansı altında lisanslanmıştır.
