# TST Jurisprudência: Big Data Gathering System

Bu proje, Brezilya Yüksek İş Mahkemesi (TST) veri tabanındaki **~8 milyon kararı** (Acórdãos, Súmulas vb.) toplamak için tasarlanmış, yüksek performanslı ve dağıtık bir scraping mimarisidir.

---

## Sistem Mimarisi

Sistem, hedef sunucunun hız sınırlamalarını (Rate Limiting) ve IP bazlı engellemelerini aşmak için **Proxy Mesh** yapısını kullanır.

| Bileşen | Rol |
|---|---|
| **Scraper** (Python / Scrapling) | Asenkron G/Ç kullanarak eşzamanlı veri çeker. |
| **HAProxy** (Load Balancer) | Gelen istekleri 10 farklı çıkış noktasına dağıtır. |
| **Tor Network** (10 Replicas) | Her istekte farklı bir devre üzerinden çıkarak IP rotasyonu sağlar. |

```
[ Scraper ] ──> [ HAProxy :8118 ] ──┬── [ Tor Node 1 ] ──> Internet
                                    ├── [ Tor Node 2 ] ──> Internet
                                    ├── [ Tor Node 3 ] ──> Internet
                                    │        ...
                                    └── [ Tor Node 10] ──> Internet
```

---

## Hızlı Başlangıç (Quick Start)

### 1. Dosya Yapısı

Proje dizininin aşağıdaki yapıda olduğundan emin olun:

```
.
├── data/               # Verilerin kaydedileceği klasör
├── main_scraper.py     # Ana toplama script'i
├── docker-compose.yml  # Proxy katmanı yapılandırması
├── haproxy.cfg         # Yük dengeleyici ayarları
└── requirements.txt    # Python bağımlılıkları
```

### 2. Proxy Katmanını Ayağa Kaldırma

Önce ağ altyapısını başlatın. Bu komut **10 adet Tor düğümü** ve **1 adet HAProxy** oluşturur:

```bash
docker-compose up -d
```

### 3. Python Bağımlılıklarını Kurma

Scrapling ve asenkron dosya yönetimi için gerekli kütüphaneleri yükleyin:

```bash
pip install scrapling aiofiles
playwright install chromium
```

### 4. Operasyonu Başlatma

```bash
python main_scraper.py
```

---

## Teknik Bileşen Detayları

### HAProxy Konfigürasyonu (`haproxy.cfg`)

Dinamik ölçeklendirme için `server-template` kullanılmıştır. Tor düğümleri kapansa veya artsa bile HAProxy otomatik olarak güncellenir.

```
defaults
    mode http
    timeout connect 5000ms
    timeout client 50000ms
    timeout server 50000ms

frontend http-in
    bind *:8118
    default_backend tor_pool

backend tor_pool
    balance roundrobin
    server-template tor- 10 tor-node:9050 check
```

### Docker Orkestrasyonu (`docker-compose.yml`)

```yaml
services:
  tor-node:
    image: pickapp/tor-proxy:latest
    deploy:
      replicas: 10
    environment:
      - NEW_NYM_INTERVAL=300
    restart: always

  haproxy:
    image: haproxy:2.8
    volumes:
      - ./haproxy.cfg:/usr/local/etc/haproxy/haproxy.cfg:ro
    ports:
      - "8118:8118"
    depends_on:
      - tor-node
```

---

## Veri Yönetimi ve Güvenlik

- **JSONL Formatı:** 8 milyon kayıt yaklaşık **100GB+** yer kaplayabilir. JSONL formatı sayesinde veriler satır satır okunabilir, dosyanın tamamının belleğe yüklenmesine gerek kalmaz.

- **Checkpointing:** Script, kategori bazlı ilerler. Eğer bir kesinti olursa, `main_scraper.py` içindeki `range(start, end)` değerleri güncellenerek kaldığı yerden devam edilebilir.

- **User-Agent Rotasyonu:** Scrapling motoru, her istekte farklı ve geçerli tarayıcı parmak izleri kullanarak "Bot Detection" sistemlerini bypass eder.

---

## Kapasite

| Metrik | Değer |
|---|---|
| Proxy Havuzu | 10 Paralel Tor Kanalı |
| Hedef Veri | ~8 Milyon Kayıt |
| Tahmini Depolama | 100GB+ (JSONL) |
