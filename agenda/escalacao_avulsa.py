"""Posta a arte de escalação de UM jogo fora da agenda (pedido pontual).
Uso: python3 agenda/escalacao_avulsa.py <cod_liga_espn> <event_id> "<Mandante>" "<Visitante>" "<Nome da competição>" HH:MM
Sai sem postar se: já postado (posts.json), jogo já começou, ou titulares ainda não divulgados."""
import json, sys, os, subprocess, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arte_escalacao import arte
cod, ev, casa, fora, nl, hora = sys.argv[1:7]
CHAT = "-1003873202735"
hoje = dt.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
get = lambda u: json.load(urllib.request.urlopen(u, timeout=20))
s = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{cod}/summary?event={ev}")
tl = {r["homeAway"]: r["team"]["id"] for r in s.get("rosters", []) if r.get("homeAway")}
chave = f"{hoje}|{tl.get('home')}|{tl.get('away')}"
posts = json.load(open("posts.json"))
if any(chave in p.get("jogos", []) for p in posts if p.get("tipo") == "escalacao"):
    print("já postado"); sys.exit(0)
st = s.get("header", {}).get("competitions", [{}])[0].get("status", {}).get("type", {}).get("state")
if st and st != "pre":
    print("jogo já começou"); sys.exit(0)
for r in s.get("rosters", []):
    if sum(1 for a in r.get("roster", []) if a.get("starter")) < 11:
        print("titulares ainda não divulgados"); sys.exit(0)
if len(tl) < 2:
    print("titulares ainda não divulgados"); sys.exit(0)
u = lambda i: f"https://a.espncdn.com/i/teamlogos/soccer/500/{i}.png"
arq = "/tmp/escalacao-avulsa.png"
arte({"casa": casa, "fora": fora, "liga": nl, "hora": hora, "lc": u(tl["home"]), "lf": u(tl["away"])}, s, arq)
token = os.environ.get("TELEGRAM_TOKEN") or "__SAVED_KEY__"
r = json.loads(subprocess.run(["curl", "-s", f"https://api.telegram.org/bot{token}/sendPhoto", "-F", f"chat_id={CHAT}",
    "-F", f"photo=@{arq}", "-F", f"caption=📋 Escalações: {casa} x {fora} · {nl} · {hora.replace(':', 'h')}"],
    capture_output=True, text=True).stdout or "{}")
if not r.get("ok"):
    sys.exit(f"ERRO Telegram: {r.get('description')}")
posts.append({"message_id": r["result"]["message_id"], "data": str(hoje), "tipo": "escalacao", "jogos": [chave]})
json.dump(posts, open("posts.json", "w"), ensure_ascii=False)
print("publicado", r["result"]["message_id"])
