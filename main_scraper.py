import asyncio
import json
import random
import os
import aiofiles
from scrapling import fetchers

# --- 1. YAPILANDIRMA VE SABİTLER ---
KATEGORILER = {
    "1": "Acordaos",
    "2": "Sumulas",
    "3": "OJs",
    "4": "Precedentes_Normativos"
}

# 8 Milyon veri için teorik limit (Sayfa başı 20 kayıttan 400.000 sayfa)
MAX_PAGES_PER_CATEGORY = 500000 
CONCURRENT_REQUESTS = 15  # Aynı anda atılacak istek sayısı
PROXY_URL = "http://localhost:8118" # HAProxy + Tor Mesh adresi

# --- 2. DOSYA SİSTEMİ HAZIRLIĞI ---
BASE_PATH = os.path.join(os.getcwd(), "data")

def prepare_folders():
    os.makedirs(BASE_PATH, exist_ok=True)
    for cat_name in KATEGORILER.values():
        os.makedirs(os.path.join(BASE_PATH, cat_name), exist_ok=True)

# --- 3. VERİ KAYIT FONKSİYONU ---
async def save_records(cat_name, records):
    if not records:
        return
    
    file_path = os.path.join(BASE_PATH, cat_name, f"{cat_name}_raw.jsonl")
    
    # Asenkron dosya yazma işlemi (aiofiles performans sağlar)
    async with aiofiles.open(file_path, mode="a", encoding="utf-8") as f:
        for record in records:
            await f.write(json.dumps(record, ensure_ascii=False) + "\n")

# --- 4. SAYFA TARAMA FONKSİYONU ---
async def scrape_page(fetcher, cat_id, page, semaphore):
    cat_name = KATEGORILER[str(cat_id)]
    async with semaphore:
        offset = (page - 1) * 20
        # Cache engellemek için random query eklenmiştir
        target_url = f"https://jurisprudencia-backend2.tst.jus.br/rest/pesquisa-textual/{cat_id}/{offset}?v={random.random()}"
        
        payload = {
            "ou": None, "e": None, "termoExato": "", "naoContem": None, 
            "ementa": None, "dispositivo": None, "assuntos": [], 
            "classesProcessuais": [], "convocados": [], "indicadores": [], 
            "ministros": [], "numeracaoUnica": {"numero": None, "digito": None, "ano": None, "orgao": "5", "tribunal": None, "vara": None},
            "orgao": "TST", "orgaosJudicantes": [],
            "tipos": ["ACORDAO", "DESPACHO", "SUM", "PN", "OJ", "DESPGP", "DESPGVP", "DESPGCG"]
        }

        try:
            response = await fetcher.post(
                target_url, 
                data=json.dumps(payload), 
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://jurisprudencia.tst.jus.br",
                    "Referer": "https://jurisprudencia.tst.jus.br/",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
                }
            )

            if response.status == 200:
                data = response.json()
                records = data.get('registros', [])
                
                if records:
                    await save_records(cat_name, records)
                    print(f"✅ [{cat_name}] Sayfa {page} bitti. +{len(records)} kayıt eklendi.")
                    return len(records)
                else:
                    # Kayıt dönmediyse bu kategorinin sonuna gelinmiş olabilir
                    return 0
            
            elif response.status == 429:
                print(f"⚠️ [Rate Limit] {cat_name} Sayfa {page} engellendi. Bekleniyor...")
                await asyncio.sleep(5)
                return -1 # Hata durumunda -1 dönerek batch kontrolü sağlarız
            
            else:
                print(f"❌ [Hata {response.status}] {cat_name} Sayfa {page}")
                return -1

        except Exception as e:
            print(f"💥 [Kritik Hata] {cat_name} Sayfa {page}: {e}")
            return -1

# --- 5. ANA YÜRÜTÜCÜ ---
async def main():
    prepare_folders()
    
    # Scrapling Fetcher yapılandırması
    # Proxy katmanı HAProxy (Port 8118) üzerinden Tor ağına bağlanır
    fetcher = fetchers.AsyncFetcher(proxy=PROXY_URL)
    semaphore = asyncio.Semaphore(CONCURRENT_REQUESTS)

    print(f"🚀 TST Scraper Başlatıldı. Hedef: ~8 Milyon Veri")
    print(f"🔗 Proxy: {PROXY_URL} | Eşzamanlı İstek: {CONCURRENT_REQUESTS}")

    for cat_id, cat_name in KATEGORILER.items():
        print(f"\n--- 📂 Kategori: {cat_name} Başlıyor ---")
        
        # Sayfaları 50'şerli "Batch" gruplar halinde işle (Bellek dostu)
        batch_size = 50
        for current_page_start in range(1, MAX_PAGES_PER_CATEGORY, batch_size):
            tasks = []
            for p in range(current_page_start, current_page_start + batch_size):
                tasks.append(scrape_page(fetcher, cat_id, p, semaphore))
            
            results = await asyncio.gather(*tasks)
            
            # Eğer bir batch'in tamamı 0 kayıt döndüyse kategori bitmiştir
            if all(r == 0 for r in results):
                print(f"🏁 {cat_name} kategorisi için tüm veriler toplandı.")
                break
            
            # Ara verme (Sunucuyu yormamak ve Tor IP değişimine izin vermek için)
            await asyncio.sleep(0.5)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 İşlem kullanıcı tarafından durduruldu.")