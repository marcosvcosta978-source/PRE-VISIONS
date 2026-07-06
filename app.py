import streamlit as st
import requests
import google.generativeai as genai
import os
import json
import sqlite3
import pandas as pd
from dotenv import load_dotenv
from datetime import datetime
import pytz

# ==========================================
# CONFIGURAÇÕES DA PÁGINA
# ==========================================
st.set_page_config(page_title="Gestor de Previsões Pro", page_icon="⚽", layout="wide", initial_sidebar_state="expanded")

# ==========================================
# CSS SOFISTICADO
# ==========================================
st.markdown("""
<style>
    .stApp { background-color: #0b0e14; color: #e0e6ed; }
    .match-container {
        background: linear-gradient(145deg, #121822, #18202d); border: 1px solid #232d3f;
        border-radius: 12px; padding: 20px; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.4);
        transition: transform 0.2s ease;
    }
    .match-container:hover { transform: translateY(-2px); border-color: #3b4b6b; }
    .team-name { font-size: 18px; font-weight: 700; color: #ffffff; text-align: center; }
    .vs-text { color: #5a6b8c; font-size: 13px; font-weight: bold; text-align: center; letter-spacing: 1px; }
    .match-time { color: #f43f5e; font-size: 15px; font-weight: 800; text-align: center; margin-top: 4px; }
    .comp-badge { display: inline-block; background: rgba(244, 63, 94, 0.1); color: #f43f5e; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; border: 1px solid rgba(244, 63, 94, 0.2); }
    .prediction-box { background: rgba(15, 23, 42, 0.6); border: 1px solid #1e293b; border-radius: 12px; padding: 20px; margin-top: 15px; }
    .pred-score-title { font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px; text-align: center; }
    .pred-score-value { font-size: 42px; font-weight: 900; color: #10b981; text-align: center; text-shadow: 0 0 10px rgba(16, 185, 129, 0.2); }
    .pred-winner { font-size: 14px; color: #cbd5e1; text-align: center; margin-bottom: 10px; }
    .market-card { background: #1e293b; border-radius: 8px; padding: 12px; text-align: center; border-left: 3px solid #3b82f6; height: 100%; }
    .market-card.red { border-left-color: #f43f5e; }
    .market-card.green { border-left-color: #10b981; }
    .market-card.yellow { border-left-color: #eab308; }
    .market-title { font-size: 11px; color: #94a3b8; text-transform: uppercase; font-weight: bold; margin-bottom: 5px; }
    .market-value { font-size: 15px; color: #f8fafc; font-weight: 700; }
    .scorer-pill { background: #334155; border-radius: 20px; padding: 6px 12px; margin: 4px; display: inline-block; font-size: 13px; color: #f8fafc; border: 1px solid #475569; }
    .card-pill { background: #4a4a1a; border-radius: 20px; padding: 6px 12px; margin: 4px; display: inline-block; font-size: 13px; color: #ffd700; border: 1px solid #73630b; }
    .h2h-box { background: rgba(15,23,42,0.4); border: 1px solid #1e293b; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
    .h2h-title { font-size: 14px; font-weight: bold; color: #e0e6ed; margin-bottom: 6px; }
    .h2h-stat { font-size: 13px; color: #cbd5e1; margin-left: 10px; }
    .multipla-box { background: #0f3460; border: 1px solid #e94560; border-radius: 10px; padding: 12px; margin-bottom: 8px; }
    .ganhou-badge { background: #1a6b3c; color: #7ee8a2; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: bold; }
    .perdeu-badge { background: #6b1a1a; color: #e88; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: bold; }
    .pendente-badge { background: #4a4a1a; color: #ffd700; border-radius: 6px; padding: 2px 8px; font-size: 12px; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# BANCO DE DADOS (SQLite)
# ==========================================
DB_FILE = "apostas_salvas.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS multiplas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_salva TEXT, selecoes TEXT,
            odd_total REAL, valor_investido REAL, retorno_potencial REAL,
            status TEXT DEFAULT 'Pendente', lucro_real REAL DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def salvar_multipla(selecoes, odd_total, valor, retorno):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    hoje = datetime.now().strftime("%d/%m/%Y %H:%M")
    c.execute('''
        INSERT INTO multiplas (data_salva, selecoes, odd_total, valor_investido, retorno_potencial, status, lucro_real)
        VALUES (?, ?, ?, ?, ?, 'Pendente', 0)
    ''', (hoje, json.dumps(selecoes, ensure_ascii=False), odd_total, valor, retorno))
    conn.commit()
    conn.close()

def atualizar_resultado(aposta_id, novo_status, valor_investido, retorno_potencial):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    lucro = round(retorno_potencial - valor_investido, 2) if novo_status == "Ganhou" else (-round(valor_investido, 2) if novo_status == "Perdeu" else 0)
    c.execute("UPDATE multiplas SET status=?, lucro_real=? WHERE id=?", (novo_status, lucro, aposta_id))
    conn.commit()
    conn.close()

def ler_multiplas():
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM multiplas ORDER BY id DESC", conn)
    conn.close()
    return df

init_db()

# ==========================================
# VARIÁVEIS DE AMBIENTE E API
# ==========================================
load_dotenv()
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_FOOTBALL_KEY or not GOOGLE_API_KEY:
    st.error("Chaves de API não configuradas no arquivo .env!")
    st.stop()

genai.configure(api_key=GOOGLE_API_KEY)
BASE_URL = "https://v3.football.api-sports.io"
HEADERS = {"x-apisports-key": API_FOOTBALL_KEY}

# ==========================================
# FUNÇÕES DE DADOS (API-FOOTBALL v3)
# ==========================================
@st.cache_data(ttl=3600)
def get_today_matches():
    hoje = datetime.now(pytz.timezone('America/Sao_Paulo')).strftime("%Y-%m-%d")
    r = requests.get(f"{BASE_URL}/fixtures?date={hoje}&timezone=America/Sao_Paulo", headers=HEADERS)
    return r.json().get("response", []) if r.status_code == 200 else []

@st.cache_data(ttl=86400)
def get_h2h_matches_detailed(home_id, away_id):
    """Busca o H2H e depois busca os eventos/estatísticas de cada um dos últimos jogos"""
    # 1. Pega os IDs dos últimos 5 jogos do H2H
    r_h2h = requests.get(f"{BASE_URL}/fixtures/headtohead?h2h={home_id}-{away_id}&timezone=America/Sao_Paulo", headers=HEADERS)
    if r_h2h.status_code != 200: return [], "Sem histórico H2H na API."
    
    fixtures = [m for m in r_h2h.json().get("response", []) if m.get("fixture", {}).get("status", {}).get("short") in ["FT", "AET", "PEN"]][:5]
    if not fixtures: return [], "Sem confrontos diretos recentes (finalizados)."
    
    fixture_ids = [str(f['fixture']['id']) for f in fixtures]
    ids_str = "-".join(fixture_ids) # Formato para o endpoint de IDs
    
    # 2. Busca detalhes desses jogos
    r_det = requests.get(f"{BASE_URL}/fixtures?ids={ids_str}&timezone=America/Sao_Paulo", headers=HEADERS)
    if r_det.status_code != 200: return [], "Falha ao buscar detalhes dos jogos do H2H."
    
    detailed_matches = r_det.json().get("response", [])
    history_text_llm = []
    history_ui = []
    
    for match in detailed_matches:
        date = match['fixture']['date'][:10]
        home = match['teams']['home']['name']
        away = match['teams']['away']['name']
        score_home = match['score']['fulltime']['home']
        score_away = match['score']['fulltime']['away']
        
        events = match.get('events', [])
        stats = match.get('statistics', [])
        
        gols = [e['player']['name'] for e in events if e['type'] == 'Goal' and e['player']['name']]
        amarelos = [e['player']['name'] for e in events if e['type'] == 'Card' and 'Yellow' in e['detail'] and e['player']['name']]
        
        # Somar escanteios das duas equipes
        escanteios = 0
        if stats:
            for team_stat in stats:
                for stat_item in team_stat.get('statistics', []):
                    if stat_item['type'] == 'Corner Kicks' and stat_item['value']:
                        escanteios += int(stat_item['value'])
        
        llm_line = f"[{date}] {home} {score_home}x{score_away} {away} | Escanteios: {escanteios} | Cartões Amarelos ({len(amarelos)}): {', '.join(amarelos)} | Gols: {', '.join(gols)}"
        history_text_llm.append(llm_line)
        
        history_ui.append({
            "title": f"🗓️ {date} | {home} {score_home} x {score_away} {away}",
            "escanteios": escanteios,
            "cartoes": amarelos,
            "gols": gols
        })
        
    return history_ui, "\n".join(history_text_llm)

@st.cache_data(ttl=10800)
def get_team_stats(league_id, season, team_id):
    r = requests.get(f"{BASE_URL}/teams/statistics?league={league_id}&season={season}&team={team_id}", headers=HEADERS)
    if r.status_code != 200: return {}
    data = r.json().get("response", {})
    if not data: return {}
    return {
        "form": data.get("form", ""),
        "goals_for_avg": data.get("goals", {}).get("for", {}).get("average", {}).get("total", "0"),
        "goals_against_avg": data.get("goals", {}).get("against", {}).get("average", {}).get("total", "0"),
        "clean_sheets": data.get("clean_sheet", {}).get("total", 0),
        "failed_to_score": data.get("failed_to_score", {}).get("total", 0),
        "cards_yellow": sum([v.get("total", 0) or 0 for v in data.get("cards", {}).get("yellow", {}).values() if isinstance(v, dict)]),
        "cards_red": sum([v.get("total", 0) or 0 for v in data.get("cards", {}).get("red", {}).values() if isinstance(v, dict)]),
    }

@st.cache_data(ttl=86400)
def get_team_squad(team_id):
    """Busca o elenco atual do time para evitar que a IA invente jogadores ausentes."""
    r = requests.get(f"{BASE_URL}/players/squads?team={team_id}", headers=HEADERS)
    if r.status_code != 200: return []
    data = r.json().get("response", [])
    if not data: return []
    players = data[0].get("players", [])
    
    # Retorna quase todo o elenco de linha para que a IA preveja tanto gols quanto cartões
    active_players = [p['name'] for p in players if p.get('position') in ['Attacker', 'Midfielder', 'Defender']]
    return active_players

# ==========================================
# FUNÇÃO DA IA (GEMINI)
# ==========================================
def predict_score(model_name, home, home_id, away, away_id, comp_name, comp_id, season):
    model = genai.GenerativeModel(model_name)
    
    h2h_ui, h2h_text = get_h2h_matches_detailed(home_id, away_id)

    home_stats = get_team_stats(comp_id, season, home_id)
    away_stats = get_team_stats(comp_id, season, away_id)
    
    home_squad = get_team_squad(home_id)
    away_squad = get_team_squad(away_id)

    def fmt_st(name, st):
        if not st: return f"{name}: sem estatísticas."
        return (f"{name} — Forma: {st.get('form')} | "
                f"Gols Feitos(avg): {st.get('goals_for_avg')} | Sofridos(avg): {st.get('goals_against_avg')} | "
                f"Clean Sheets: {st.get('clean_sheets')} | Cartões Amarelos: {st.get('cards_yellow')}")

    prompt = f"""
Você é um Tipster Profissional e Analista de Dados de Futebol brasileiro.

=== PARTIDA ===
{home} vs {away} | Competição: {comp_name}

=== CONFRONTOS DIRETOS HISTÓRICOS (H2H com DETALHES) ===
{h2h_text}

=== ESTATÍSTICAS DA TEMPORADA ATUAL ===
{fmt_st(home, home_stats)}
{fmt_st(away, away_stats)}

=== ELENCO ATUAL (Linha) ===
{home}: {', '.join(home_squad) if home_squad else 'Sem dados.'}
{away}: {', '.join(away_squad) if away_squad else 'Sem dados.'}

REGRAS OBRIGATÓRIAS (PUNIÇÃO SE DESCUMPRIR):
1. TRADUZA OS NOMES DOS TIMES PARA PORTUGUÊS-BR (Ex: Spain -> Espanha).
2. NÃO USE INGLÊS. Use termos em PT-BR: "Mais de 2.5", "Menos de 2.5", etc (NUNCA USE Over/Under).
3. PARA MARCADORES E CARTÕES, ESCOLHA **EXCLUSIVAMENTE** JOGADORES DA LISTA DE ELENCO ACIMA.
4. Para o Handicap, traduza o nome do time.

INSTRUÇÃO:
Analise o H2H detalhado (gols, cartões, escanteios) e as Estatísticas de Temporada.
Retorne ESTRITAMENTE o seguinte JSON:
{{
    "placar_previsto": "ex: 2-1",
    "vencedor_provavel": "Nome do Time em Português ou Empate",
    "justificativa_curta": "Razão analítica baseada nos dados estatísticos em máximo 2 frases (em PT-BR).",
    "handicap_sugerido": "Sugestão de Handicap Asiático (ex: Espanha -0.5)",
    "gols_over_under": "Sugestão de Gols (ex: Mais de 2.5)",
    "escanteios_tendencia": "Sugestão de Escanteios (ex: Menos de 10.5)",
    "cartoes_tendencia": "Sugestão de Cartões totais (ex: Mais de 4.5 Amarelos)",
    "marcadores_provaveis": ["Jogador A (Espanha)", "Jogador B (Alemanha)"],
    "cartao_jogador_provavel": "Nome do Jogador que mais tem chance de tomar amarelo (Time)"
}}
    """
    with st.spinner(f"🔮 IA ({model_name}) minerando gols, cartões e escanteios dos jogos passados..."):
        try:
            resp = model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(response_mime_type="application/json")
            )
            clean = resp.text.replace("```json", "").replace("```", "").strip()
            return json.loads(clean), h2h_ui
        except Exception as e:
            return {"erro": str(e)}, []

# ==========================================
# SIDEBAR
# ==========================================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/5328/5328080.png", width=60)
    st.title("Gestor de Previsões")
    
    st.markdown("---")
    st.markdown("### Configurações da IA")
    selected_model = st.selectbox(
        "Selecione o Modelo Gemini:", 
        ["gemini-3.5-flash", "gemini-1.5-pro", "gemini-1.5-flash"]
    )
    
    st.markdown("---")
    st.markdown("### Meu Carrinho")
    if "multipla" not in st.session_state: st.session_state.multipla = []
    st.write(f"🛒 Seleções ativas: **{len(st.session_state.multipla)}**")
    if st.button("Ver Múltipla Completa"): st.info("Acesse a aba '🎰 Minha Múltipla'.")

def add_to_multipla(jogo_label, placar, mercado, odd):
    for s in st.session_state.multipla:
        if s["jogo"] == jogo_label:
            st.warning("Jogo já está na múltipla!")
            return
    st.session_state.multipla.append({"jogo": jogo_label, "placar_previsto": placar, "mercado": mercado, "odd": odd})

# ==========================================
# UI PRINCIPAL
# ==========================================
tab_jogos, tab_multipla, tab_banco = st.tabs([
    "🏟️ Jogos de Hoje (BRT)", 
    "🎰 Minha Múltipla", 
    "📂 Histórico de Apostas"
])

# ---- TAB 1: JOGOS ----
with tab_jogos:
    st.markdown("##### 📅 Jogos Agendados para Hoje (Horário de Brasília)")
    matches = get_today_matches()

    if not matches:
        st.info("Nenhum jogo encontrado para hoje ou limite da API excedido.")
    else:
        comps = sorted(list(set([m['league']['name'] for m in matches])))
        comps.insert(0, "🏆 Todas as Competições")

        selected_comp = st.selectbox("Filtrar por Campeonato:", comps)
        filtered = matches if selected_comp == "🏆 Todas as Competições" else [m for m in matches if m['league']['name'] == selected_comp]
        st.caption(f"{len(filtered)} jogos encontrados.")

        for match in filtered[:40]:
            mid = match['fixture']['id']
            mtime = match['fixture']['date'][11:16]
            
            home = match['teams']['home']['name']
            home_id = match['teams']['home']['id']
            home_crest = match['teams']['home']['logo']
            
            away = match['teams']['away']['name']
            away_id = match['teams']['away']['id']
            away_crest = match['teams']['away']['logo']
            
            comp_name = match['league']['name']
            comp_id = match['league']['id']
            season = match['league']['season']

            st.markdown("<div class='match-container'>", unsafe_allow_html=True)
            
            c1, c2, c3, c4, c5 = st.columns([1.5, 3.5, 2, 3.5, 1.5], vertical_alignment="center")
            with c1: st.markdown(f"<div style='text-align:right'><img src='{home_crest}' width='50'></div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div class='team-name' style='text-align:right'>{home}</div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div class='vs-text'>VS</div><div class='match-time'>{mtime}</div>", unsafe_allow_html=True)
            with c4: st.markdown(f"<div class='team-name' style='text-align:left'>{away}</div>", unsafe_allow_html=True)
            with c5: st.markdown(f"<div style='text-align:left'><img src='{away_crest}' width='50'></div>", unsafe_allow_html=True)

            st.markdown(f"<div style='text-align:center; margin-top:10px;'><span class='comp-badge'>{comp_name}</span></div>", unsafe_allow_html=True)

            with st.expander("📊 Análise Avançada e Previsão"):
                if st.button("🧠 Gerar Análise de Mercados", key=f"btn_{mid}", use_container_width=True):
                    result, h2h_ui = predict_score(selected_model, home, home_id, away, away_id, comp_name, comp_id, season)
                    st.session_state[f"prev_{mid}"] = result
                    st.session_state[f"h2h_{mid}"] = h2h_ui

                if f"prev_{mid}" in st.session_state:
                    prev = st.session_state[f"prev_{mid}"]
                    h2h_ui = st.session_state.get(f"h2h_{mid}", [])

                    if "erro" in prev:
                        st.error(prev["erro"])
                    else:
                        st.markdown("<div class='prediction-box'>", unsafe_allow_html=True)
                        st.markdown(f"<div class='pred-score-title'>Placar Exato Esperado</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='pred-score-value'>{prev.get('placar_previsto','?')}</div>", unsafe_allow_html=True)
                        st.markdown(f"<div class='pred-winner'>Vencedor Provável: <b>{prev.get('vencedor_provavel','')}</b></div>", unsafe_allow_html=True)
                        st.info(f"**Insight da IA:** {prev.get('justificativa_curta', '')}")
                        
                        st.markdown("<br>", unsafe_allow_html=True)
                        
                        mc1, mc2, mc3, mc4 = st.columns(4)
                        with mc1: st.markdown(f"<div class='market-card blue'><div class='market-title'>Handicap</div><div class='market-value'>{prev.get('handicap_sugerido','-')}</div></div>", unsafe_allow_html=True)
                        with mc2: st.markdown(f"<div class='market-card green'><div class='market-title'>Gols O/U</div><div class='market-value'>{prev.get('gols_over_under','-')}</div></div>", unsafe_allow_html=True)
                        with mc3: st.markdown(f"<div class='market-card yellow'><div class='market-title'>Escanteios</div><div class='market-value'>{prev.get('escanteios_tendencia','-')}</div></div>", unsafe_allow_html=True)
                        with mc4: st.markdown(f"<div class='market-card red'><div class='market-title'>Cartões</div><div class='market-value'>{prev.get('cartoes_tendencia','-')}</div></div>", unsafe_allow_html=True)
                            
                        st.markdown("<br>", unsafe_allow_html=True)
                        
                        marcadores = prev.get("marcadores_provaveis", [])
                        cartao = prev.get("cartao_jogador_provavel", "")
                        
                        if marcadores or cartao:
                            st.markdown("**⚽ Previsões Individuais (Baseado no Elenco Atual):**")
                            pills_html = ""
                            if marcadores:
                                pills_html += " ".join([f"<span class='scorer-pill'>🎯 {m}</span>" for m in marcadores])
                            if cartao:
                                pills_html += f" <span class='card-pill'>🟨 Cartão: {cartao}</span>"
                            st.markdown(pills_html, unsafe_allow_html=True)
                            
                        st.markdown("</div>", unsafe_allow_html=True)

                        if h2h_ui:
                            with st.expander("📅 Raio-X Detalhado: Últimos Confrontos Diretos"):
                                for item in h2h_ui:
                                    st.markdown(f"<div class='h2h-box'>", unsafe_allow_html=True)
                                    st.markdown(f"<div class='h2h-title'>{item['title']}</div>", unsafe_allow_html=True)
                                    st.markdown(f"<div class='h2h-stat'><b>🚩 Escanteios no jogo:</b> {item['escanteios']}</div>", unsafe_allow_html=True)
                                    
                                    amarelos_str = ", ".join(item['cartoes']) if item['cartoes'] else "Nenhum"
                                    st.markdown(f"<div class='h2h-stat'><b>🟨 Cartões Amarelos ({len(item['cartoes'])}):</b> {amarelos_str}</div>", unsafe_allow_html=True)
                                    
                                    gols_str = ", ".join(item['gols']) if item['gols'] else "0x0 (Sem gols)"
                                    st.markdown(f"<div class='h2h-stat'><b>⚽ Gols:</b> {gols_str}</div>", unsafe_allow_html=True)
                                    st.markdown(f"</div>", unsafe_allow_html=True)

                        st.markdown("---")
                        ca, cb, cc = st.columns([1, 2, 2])
                        with ca: odd_sel = st.number_input("ODD:", min_value=1.01, value=1.50, step=0.05, key=f"odd_{mid}")
                        with cb: mercado_sel = st.selectbox("Mercado Escolhido:", [
                            "Placar Exato", "Vencedor", "Handicap Asiático",
                            "Mais/Menos Gols", "Mais/Menos Escanteios", "Cartão de Jogador", "Marcador"
                        ], key=f"merc_{mid}")
                        with cc:
                            st.markdown("<br>", unsafe_allow_html=True)
                            if st.button("🛒 Adicionar à Múltipla", key=f"add_{mid}", type="primary"):
                                add_to_multipla(f"{home} x {away}", prev.get('placar_previsto', ''), mercado_sel, odd_sel)
                                st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)

# ---- TAB 2: MÚLTIPLA ----
with tab_multipla:
    st.header("🎰 Minha Múltipla")
    cart = st.session_state.multipla

    if not cart:
        st.info("Sua múltipla está vazia. Volte aos Jogos de Hoje e adicione seleções.")
    else:
        odd_total = 1.0
        for sel in cart: odd_total *= sel["odd"]
        odd_total = round(odd_total, 4)

        for i, sel in enumerate(cart):
            c1, c2 = st.columns([5, 1])
            with c1:
                st.markdown(f"<div class='multipla-box'><b>⚽ {sel['jogo']}</b><br>Mercado: <i>{sel['mercado']}</i> | ODD: <b style='color:#7ee8a2'>{sel['odd']}</b></div>", unsafe_allow_html=True)
            with c2:
                st.markdown("<br>", unsafe_allow_html=True)
                if st.button("❌", key=f"rem_{i}"):
                    st.session_state.multipla.pop(i); st.rerun()

        st.divider()
        c1, c2, c3 = st.columns(3)
        with c1: st.metric("Odd Total", f"{odd_total:.4f}")
        with c2: valor_mult = st.number_input("💰 Valor a Apostar (R$):", min_value=0.50, value=10.0, step=5.0, key="val_mult")
        with c3:
            retorno_mult = round(odd_total * valor_mult, 2)
            st.metric("Retorno Potencial", f"R$ {retorno_mult}", delta=f"Lucro: R$ {round(retorno_mult - valor_mult, 2)}")

        if st.button("💾 Salvar Múltipla", type="primary"):
            salvar_multipla(cart, odd_total, valor_mult, retorno_mult)
            st.session_state.multipla = []
            st.success("Múltipla salva!"); st.rerun()

# ---- TAB 3: P&L ----
with tab_banco:
    st.header("📂 Dashboard de P&L")
    df = ler_multiplas()

    if df.empty:
        st.info("Nenhuma aposta salva.")
    else:
        ganhas, perdidas = df[df['status'] == 'Ganhou'], df[df['status'] == 'Perdeu']
        total_inv, lucro_real = df['valor_investido'].sum(), df['lucro_real'].sum()

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Total", len(df))
        m2.metric("✅ Ganhas", len(ganhas))
        m3.metric("❌ Perdidas", len(perdidas))
        m4.metric("Investido", f"R$ {total_inv:.2f}")
        m5.metric("P&L Real", f"R$ {lucro_real:.2f}", delta=f"{'↑' if lucro_real >= 0 else '↓'} R$ {abs(lucro_real):.2f}")

        st.divider()
        for _, row in df.iterrows():
            status = row['status']
            lucro_cor = "#7ee8a2" if row['lucro_real'] >= 0 else "#e88"
            
            with st.container(border=True):
                c1, c2 = st.columns([4, 2])
                with c1: st.markdown(f"**#{row['id']}** — {row['data_salva']} &nbsp; **[{status}]**", unsafe_allow_html=True)
                with c2: st.markdown(f"ODD: **{row['odd_total']:.4f}** | P&L: <b style='color:{lucro_cor}'>R$ {row['lucro_real']:.2f}</b>", unsafe_allow_html=True)

                if status == "Pendente":
                    b1, b2, _ = st.columns([1, 1, 4])
                    with b1:
                        if st.button("✅ Ganhou", key=f"g_{row['id']}"):
                            atualizar_resultado(row['id'], "Ganhou", row['valor_investido'], row['retorno_potencial']); st.rerun()
                    with b2:
                        if st.button("❌ Perdeu", key=f"p_{row['id']}"):
                            atualizar_resultado(row['id'], "Perdeu", row['valor_investido'], row['retorno_potencial']); st.rerun()
