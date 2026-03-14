import requests
import json
import base64
import pandas as pd
from datetime import datetime
import time
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# Importa credenciais
try:
    from token_autenticacao import SECRET_KEY
except ImportError:
    print("❌ ERRO: Arquivo token_autenticacao.py não encontrado!")
    exit(1)

# ==========================================
# CONFIGURAÇÕES
# ==========================================

APP_ID = "207"
BASE_URL_V2 = "https://api.prod.upland.me/developers-api/v2"
BASE_URL_PUBLIC = "https://api.prod.upland.me/api"

credentials = f"{APP_ID}:{SECRET_KEY}"
auth_token = base64.b64encode(credentials.encode()).decode()

HEADERS = {
    "Authorization": f"Basic {auth_token}",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

HEADERS_PUBLIC = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# ==========================================
# CONFIGURAÇÕES DA BUSCA
# ==========================================

SEARCH_ALL_CITIES = True

SPECIFIC_CITIES = [
    "Washington",
    "Berlin",
]

PAGE_SIZE = 100

# --- Paralelismo ---
# Quantas cidades varrer simultaneamente
WORKERS_CIDADES = 3
# Quantas propriedades buscar detalhes simultaneamente (por cidade)
WORKERS_DETALHES = 8

# Delays para não estourar rate limit
DELAY_PAGINAS = 0.2
DELAY_DETALHES = 0.1

CITIES_FILE = "cities_data.json"

# Lock para prints concorrentes não se misturarem
_print_lock = threading.Lock()

def log(msg):
    with _print_lock:
        print(msg, flush=True)

# ==========================================
# FUNÇÕES
# ==========================================

def carregar_cidades():
    caminho = Path(CITIES_FILE)
    if not caminho.exists():
        print(f"❌ Arquivo {CITIES_FILE} não encontrado!")
        print("   Execute primeiro: python salvar_boundaries.py")
        return []
    with open(caminho, "r", encoding="utf-8") as f:
        cidades = json.load(f)
    print(f"✓ {len(cidades)} cidades carregadas de {CITIES_FILE}")
    return cidades


def filtrar_cidades(cidades, nomes_desejados):
    filtradas = [c for c in cidades if c.get("name") in nomes_desejados]
    nomes_encontrados = {c.get("name") for c in filtradas}
    for nome in nomes_desejados:
        if nome not in nomes_encontrados:
            print(f"   ⚠️  Cidade não encontrada: '{nome}'")
    return filtradas


def varrer_cidade(city_id, city_name):
    """
    Percorre todas as páginas de uma cidade via nextPageToken.
    Retorna apenas propriedades com status for_sale.
    Roda em thread própria.
    """
    url = f"{BASE_URL_V2}/properties"
    for_sale = []
    total_vistas = 0
    page_num = 0
    next_token = None

    while True:
        page_num += 1
        params = {"cityId": city_id, "pageSize": PAGE_SIZE}
        if next_token:
            params["nextPageToken"] = next_token

        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=30)

            if resp.status_code != 200:
                log(f"   [{city_name}] ⚠️  HTTP {resp.status_code} na página {page_num}")
                break

            data = resp.json()
            results = data.get("results", [])
            if not results:
                break

            total_vistas += len(results)

            for prop in results:
                status = prop.get("status", "").lower().replace(" ", "")
                if status in ["forsale", "for_sale"]:
                    prop["_city_id"] = city_id
                    prop["_city_name"] = city_name
                    for_sale.append(prop)

            next_token = data.get("nextPageToken")
            if not next_token:
                break

            time.sleep(DELAY_PAGINAS)

        except Exception as e:
            log(f"   [{city_name}] ❌ Erro página {page_num}: {e}")
            break

    log(f"   ✅ {city_name}: {total_vistas} vistas → {len(for_sale)} à venda")
    return for_sale


def buscar_detalhe(prop):
    """
    Busca detalhes de uma propriedade pelo endpoint público.
    Roda em thread própria dentro do pool de detalhes.
    Retorna dict formatado ou None.
    """
    prop_id = prop.get("id")
    if not prop_id:
        return None

    url = f"{BASE_URL_PUBLIC}/properties/{prop_id}"
    try:
        resp = requests.get(url, headers=HEADERS_PUBLIC, timeout=15)
        if resp.status_code != 200:
            return None
        detalhes = resp.json()
    except:
        return None

    # Reconfirma status
    status = detalhes.get("status", "").lower().replace(" ", "")
    if status not in ["forsale", "for_sale"]:
        return None

    preco, moeda = extrair_preco_e_moeda(detalhes)
    if preco == 0:
        return None

    endereco = detalhes.get("full_address") or detalhes.get("address") or "N/A"
    construcoes = extrair_construcoes(detalhes)

    bairro_raw = detalhes.get("neighborhood") or prop.get("neighborhood") or {}
    bairro = bairro_raw.get("name", "N/A") if isinstance(bairro_raw, dict) else str(bairro_raw)

    mint_price = prop.get("mintPrice") or detalhes.get("mintPrice") or detalhes.get("price") or 0

    return {
        "ID": prop_id,
        "Endereço": endereco,
        "Cidade": prop.get("_city_name", "N/A"),
        "Bairro": bairro,
        "Vendedor": detalhes.get("owner_username", "N/A"),
        "Moeda": moeda,
        "Preço de Venda": preco,
        "Mint Price (UPX)": mint_price,
        "Construções": construcoes,
        "Link": f"https://play.upland.me/?prop_id={prop_id}"
    }


def buscar_detalhes_em_paralelo(props_a_venda, city_name):
    """
    Busca detalhes de todas as propriedades de uma cidade em paralelo.
    Exibe progresso thread-safe.
    """
    total = len(props_a_venda)
    resultados = []
    concluidos = 0

    log(f"   [{city_name}] 🔍 Buscando detalhes de {total} propriedades ({WORKERS_DETALHES} threads)...")

    with ThreadPoolExecutor(max_workers=WORKERS_DETALHES) as executor:
        futures = {executor.submit(buscar_detalhe, p): p for p in props_a_venda}

        for future in as_completed(futures):
            concluidos += 1
            resultado = future.result()
            if resultado:
                resultados.append(resultado)

            # Progresso a cada 50 ou no final
            if concluidos % 50 == 0 or concluidos == total:
                log(f"   [{city_name}] ⏳ {concluidos}/{total} verificados | {len(resultados)} confirmados")

            time.sleep(DELAY_DETALHES)

    log(f"   [{city_name}] ✅ {len(resultados)} propriedades confirmadas à venda")
    return resultados


def processar_cidade_completo(cidade):
    """
    Pipeline completo de uma cidade:
    1. Varre todas as páginas
    2. Busca detalhes em paralelo
    Retorna lista de resultados formatados.
    """
    city_id = cidade.get("id")
    city_name = cidade.get("name", f"Cidade_{city_id}")

    log(f"\n🌆 Iniciando: {city_name} (cityId={city_id})")

    # Fase 1: varredura
    props_a_venda = varrer_cidade(city_id, city_name)

    if not props_a_venda:
        return []

    # Fase 2: detalhes em paralelo
    resultados = buscar_detalhes_em_paralelo(props_a_venda, city_name)
    return resultados


def extrair_preco_e_moeda(detalhes):
    on_market = detalhes.get("on_market")

    if not on_market or not isinstance(on_market, dict):
        price = detalhes.get("price")
        if price and isinstance(price, (int, float)):
            return float(price), "UPX"
        return 0.0, "N/A"

    currency = on_market.get("currency", "UPX")

    if currency == "UPX":
        token = on_market.get("token", "")
        try:
            return float(str(token).replace(" UPX", "").strip()), "UPX"
        except:
            pass

    elif currency == "USD":
        fiat = on_market.get("fiat", "")
        try:
            return float(str(fiat).replace(" FIAT", "").strip()) * 1000, "USD"
        except:
            pass

    return 0.0, currency


def extrair_construcoes(detalhes):
    buildings = detalhes.get("buildings", [])
    if buildings and isinstance(buildings, list):
        nomes = []
        for b in buildings:
            nome = b.get("buildingName", "Desconhecida")
            if nome not in nomes:
                nomes.append(nome)
        return ", ".join(nomes)

    b = detalhes.get("building")
    if b and isinstance(b, dict):
        return b.get("buildingName", "Desconhecida")

    return "Sem construção"


def salvar_excel(todos_resultados):
    if not todos_resultados:
        print("\n😔 Nenhuma propriedade para salvar")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = Path(__file__).parent / f"propriedades_a_venda_{timestamp}.xlsx"

    df = pd.DataFrame(todos_resultados)
    df = df.sort_values(["Cidade", "Preço de Venda"], ascending=True)

    with pd.ExcelWriter(str(filename), engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="À Venda", index=False)
        ws = writer.sheets["À Venda"]

        for col in ws.columns:
            max_len = max((len(str(c.value)) for c in col if c.value is not None), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 60)

        for row in range(2, len(df) + 2):
            ws.cell(row=row, column=7).number_format = "#,##0"
            ws.cell(row=row, column=8).number_format = "#,##0"

    print(f"\n✅ Arquivo salvo: {filename}")
    print(f"📊 Total de propriedades à venda: {len(todos_resultados)}")

    precos = [r["Preço de Venda"] for r in todos_resultados]
    print(f"\n💰 Estatísticas de preço:")
    print(f"   • Menor : {min(precos):,.0f}")
    print(f"   • Maior : {max(precos):,.0f}")
    print(f"   • Médio : {sum(precos) / len(precos):,.0f}")

    com = sum(1 for r in todos_resultados if r["Construções"] != "Sem construção")
    print(f"\n🏗️  Com construção : {com}")
    print(f"   Sem construção : {len(todos_resultados) - com}")

    print(f"\n🌍 Por cidade:")
    por_cidade = {}
    for r in todos_resultados:
        por_cidade.setdefault(r["Cidade"], 0)
        por_cidade[r["Cidade"]] += 1
    for cidade, qtd in sorted(por_cidade.items()):
        print(f"   {cidade}: {qtd}")


# ==========================================
# MAIN
# ==========================================

def main():
    print("=" * 80)
    print("🏘️  LEVANTAMENTO DE PROPRIEDADES À VENDA — PARALELO".center(80))
    print("=" * 80)

    todas_cidades = carregar_cidades()
    if not todas_cidades:
        return

    if SEARCH_ALL_CITIES:
        cidades = todas_cidades
        print(f"🌍 Modo: TODAS AS CIDADES ({len(cidades)} cidades)")
    else:
        print(f"🎯 Modo: CIDADES ESPECÍFICAS — {', '.join(SPECIFIC_CITIES)}")
        cidades = filtrar_cidades(todas_cidades, SPECIFIC_CITIES)
        if not cidades:
            print("❌ Nenhuma cidade válida encontrada")
            return
        print(f"   ✓ {len(cidades)} cidades selecionadas")

    print(f"\n⚡ Paralelismo:")
    print(f"   • {WORKERS_CIDADES} cidades simultâneas")
    print(f"   • {WORKERS_DETALHES} detalhes simultâneos por cidade")
    print(f"\n💡 GET /v2/properties?cityId + nextPageToken → /api/properties/{{id}}\n")
    print("=" * 80)

    todos_resultados = []
    tempo_inicio = time.time()

    # Processa N cidades em paralelo
    with ThreadPoolExecutor(max_workers=WORKERS_CIDADES) as executor:
        futures = {executor.submit(processar_cidade_completo, c): c for c in cidades}

        for future in as_completed(futures):
            cidade = futures[future]
            try:
                resultados = future.result()
                todos_resultados.extend(resultados)
                log(f"\n📌 {cidade.get('name')}: {len(resultados)} propriedades adicionadas ao total ({len(todos_resultados)} acumuladas)")
            except Exception as e:
                log(f"\n❌ Erro em {cidade.get('name')}: {e}")

    tempo = time.time() - tempo_inicio
    print(f"\n{'=' * 80}")
    print(f"🎉 CONCLUÍDO EM {tempo / 60:.1f} MINUTOS")
    print(f"{'=' * 80}")

    salvar_excel(todos_resultados)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrompido pelo usuário")
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")
        import traceback
        traceback.print_exc()