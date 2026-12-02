# IPTrace

Yetkili güvenlik-farkındalık demoları için bir **takip-linki (tracking link)** uygulaması.
Oluşturduğun bir linke tıklayan kişinin bilgilerini yakalar, sonra onu belirlediğin gerçek hedefe yönlendirir.

## Özellikler

- **IP + yaklaşık konum** (GeoIP: ülke / şehir / ISP) ve harita üzerinde noktalar
- **Tarayıcı & işletim sistemi** tespiti
- **VPN / proxy / hosting / bot** işaretleme (ip-api `proxy`/`hosting` + user-agent sezgisi)
- **Şifre korumalı panel** (oturum tabanlı giriş)
- **Link detay sayfası**: o linke özel tıklamalar + **günlük tıklama grafiği** (Chart.js)
- **Şeffaf mod** (opsiyonel, link başına): tıklayan kişi önce bilgilendirilir, onay verirse loglanır — rızalı/etik kullanım için
- **Telegram bildirimi** (opsiyonel): her tıklamada anlık mesaj

> ⚠️ **Sorumlu kullanım.** Yalnızca **senin sahibi olduğun sistemlerde** veya **açık rızası olan** kişilerle kullan. Rızası olmayan kişileri gizlice takip etmek Türkiye'de KVKK, AB'de GDPR kapsamında suçtur. Projeyi portföyünde bu çerçeveyle sun — işverenler sorumlu yaklaşımı takdir eder; "şeffaf mod" tam da bunu gösterir.

## Nasıl çalışır (teknik özet)

IP, linkten "çıkarılmaz". Biri **senin sunucuna** HTTP isteği attığında, sunucu cevabı geri gönderebilmek için kaynak IP'yi zaten görür. `app.py` bunu `X-Forwarded-For` başlığından (proxy/ngrok arkasında gerçek IP burada) veya doğrudan bağlantıdan okur, GeoIP'ye çevirir ve kaydeder.

## Kurulum

```bash
pip install -r requirements.txt
IPTRACE_PASSWORD="kendi-sifren" python app.py
```

Panel: <http://localhost:8000> → şifreyle giriş yap.

## Ortam değişkenleri

| Değişken | Açıklama | Varsayılan |
|---|---|---|
| `IPTRACE_PASSWORD` | Panel şifresi — **mutlaka değiştir** | `admin` |
| `IPTRACE_SECRET` | Oturum imza anahtarı | rastgele |
| `TG_BOT_TOKEN` | Telegram bot token'ı | kapalı |
| `TG_CHAT_ID` | Telegram chat id | kapalı |
| `PORT` | Sunucu portu | `8000` |

## Dışarıdan erişilebilir yapma

`localhost` sadece kendi makinende çalışır. Başka biri tıklayacaksa:

```bash
ngrok http 8000
```

ngrok sana `https://xxxx.ngrok-free.app` adresi verir; linklerdeki adres bu olur. Kod `X-Forwarded-For` okuduğu için proxy arkasında da gerçek IP yakalanır. Alternatif: Render / Railway / PythonAnywhere.

## Telegram bildirimi

1. Telegram'da **@BotFather** → `/newbot` → token al.
2. Botuna mesaj at, chat id'ni öğren (**@userinfobot**).
3. `TG_BOT_TOKEN` ve `TG_CHAT_ID` değişkenlerini verip çalıştır. Vermezsen uygulama sorunsuz çalışır.

## Dosyalar

```
app.py                      # Flask backend
templates/
  base.html                 # ortak arayüz/stil
  login.html                # giriş ekranı
  dashboard.html            # panel + harita
  link_detail.html          # detay + tıklama grafiği
  consent.html              # şeffaf mod onay sayfası
requirements.txt
```

## Daha ileri (portföyü güçlendirir)

- Tek seferlik / süreli linkler, link başına QR kod
- Daha güçlü bot/headless tespiti
- Veritabanını PostgreSQL'e taşıma, Docker'la paketleme
