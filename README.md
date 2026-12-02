# IPTrace

Yetkili güvenlik-farkındalık demoları için bir **takip-linki (tracking link)** uygulaması.
Oluşturduğun bir linke tıklayan kişinin bilgilerini yakalar, sonra onu belirlediğin gerçek hedefe yönlendirir.

### 🔗 Canlı demo: **https://iptrace.onrender.com**

> Uygulama Render üzerinde yayında. Aşağıdaki "kendi bilgisayarında çalıştırmak" bölümü **opsiyoneldir** — sadece kodu kendi makinende denemek istersen gerekir. Canlı siteyi kullanmak için hiçbir kurulum gerekmez.

## Özellikler

- **IP + yaklaşık konum** (GeoIP: ülke / şehir / ISP) ve OpenStreetMap harita üzerinde noktalar
- **Tarayıcı & işletim sistemi** tespiti
- **VPN / proxy / hosting / bot** işaretleme (ip-api `proxy`/`hosting` + user-agent sezgisi)
- **Otomatik kısa link** (is.gd) — her link için paylaşılabilir kısa adres
- **Şifre korumalı panel** (oturum tabanlı giriş)
- **Link detay sayfası**: o linke özel tıklamalar + **günlük tıklama grafiği** (Chart.js)
- **Şeffaf mod** (opsiyonel, link başına): tıklayan kişi önce bilgilendirilir, onay verirse loglanır — rızalı/etik kullanım için
- **Telegram bildirimi** (opsiyonel): her tıklamada anlık mesaj

> ⚠️ **Sorumlu kullanım.** Yalnızca **senin sahibi olduğun sistemlerde** veya **açık rızası olan** kişilerle kullan. Rızası olmayan kişileri gizlice takip etmek Türkiye'de KVKK, AB'de GDPR kapsamında suçtur. "Şeffaf mod" tam da bu sorumlu yaklaşımı gösterir.

## Nasıl çalışır (teknik özet)

IP, linkten "çıkarılmaz". Biri **senin sunucuna** HTTP isteği attığında, sunucu cevabı geri gönderebilmek için kaynak IP'yi zaten görür. `app.py` bunu `X-Forwarded-For` başlığından (proxy/host arkasında gerçek IP burada) veya doğrudan bağlantıdan okur, GeoIP'ye çevirir ve kaydeder.

IP tabanlı konum **yaklaşıktır** (şehir/operatör seviyesi); mobil veride operatör merkezini gösterebilir. Kesin (GPS) konum ancak tarayıcının izin kutusuyla, kişinin onayıyla alınır.

## Teknolojiler

Python · Flask · SQLite · Gunicorn · Leaflet (harita) · Chart.js · ip-api (GeoIP) · Render (deploy)

## Kendi bilgisayarında çalıştırmak (opsiyonel)

Canlı site zaten yayında; bu bölüm sadece kodu lokalde denemek içindir.

```bash
pip install -r requirements.txt
IPTRACE_PASSWORD="kendi-sifren" python app.py
```

Panel: <http://localhost:8000> → şifreyle giriş yap. (macOS'ta 5000 portu AirPlay'e ait olduğu için 8000 kullanılır.)

### Ortam değişkenleri

| Değişken | Açıklama | Varsayılan |
|---|---|---|
| `IPTRACE_PASSWORD` | Panel şifresi — **mutlaka değiştir** | `admin` |
| `IPTRACE_SECRET` | Oturum imza anahtarı | rastgele |
| `TG_BOT_TOKEN` | Telegram bot token'ı (opsiyonel) | kapalı |
| `TG_CHAT_ID` | Telegram chat id (opsiyonel) | kapalı |
| `PORT` | Sunucu portu | `8000` |

## Dosya yapısı

```
app.py                      # Flask backend (takip, panel, GeoIP, kısaltma)
templates/
  base.html                 # ortak arayüz/stil
  login.html                # giriş ekranı
  dashboard.html            # panel + harita
  link_detail.html          # detay + tıklama grafiği
  consent.html              # şeffaf mod onay sayfası
render.yaml / Procfile      # Render deploy ayarları
requirements.txt
```

## Geliştirme fikirleri

- Önizleme-botu tıklamalarını ayıklama (WhatsApp/Telegram önizlemesi iki tık olarak düşmesin)
- Tek seferlik / süreli linkler, link başına QR kod
- Veritabanını PostgreSQL'e taşıma, Docker'la paketleme
