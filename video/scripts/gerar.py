#!/usr/bin/env python3
"""Hoje Tem Jogo: jogos.json + previsoes.json + narracao.txt -> narracao Charon (Gemini TTS) + MP4 sincronizado.

Uso: python scripts/gerar.py videos/<pasta>
narracao.txt: paragrafos separados por linha em branco.
  1o paragrafo = abertura (falada sobre o card do 1o jogo; o video ja abre no 1o jogo), depois 1 paragrafo por jogo (mesma ordem do jogos.json), ultimo = encerramento.
Sem GEMINI_API_KEY, gera o video mudo com 11 s por jogo.
Refazer sem nova chamada TTS: REUSAR_WAV=<narracao.wav> e <pasta>/tempos.json (lista salva em saida/ a cada execucao).
Exporta em 4K (3840x2160, upscale lanczos dos cards 1080p) para o YouTube dar mais qualidade.
"""
import base64, difflib, json, os, re, subprocess, sys, time, unicodedata, wave
import urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

RAIZ = R.RAIZ


def run(cmd):
    subprocess.run(cmd, check=True)


def ler_config():
    cfg = {}
    for linha in open(os.path.join(RAIZ, "config", "padrao.txt"), encoding="utf-8"):
        m = re.match(r"^\s*([a-z_]+)\s*:\s*(.*)$", linha)
        if m:
            cfg[m.group(1)] = m.group(2).strip()
    return cfg


def prompt(texto, cfg):
    return ("# AUDIO PROFILE\n" + cfg.get("perfil", "") + "\n\n## THE SCENE\n" + cfg.get("cena", "") +
            "\n\n### DIRECTOR'S NOTES\n" + cfg.get("notas", "") +
            "\n\n#### TRANSCRIPT (read only this, word for word, in Brazilian Portuguese)\n" + texto)


def gerar_audio(texto, cfg, saida):
    chave = os.environ["GEMINI_API_KEY"]
    corpo = {"contents": [{"parts": [{"text": prompt(texto, cfg)}]}],
             "generationConfig": {"responseModalities": ["AUDIO"],
                                  "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": cfg.get("voz", "Charon")}}}}}
    ultimo = None
    for modelo in [m.strip() for m in cfg.get("modelo", "gemini-2.5-flash-preview-tts").split(",") if m.strip()]:
        for tent in range(3):
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                                         data=json.dumps(corpo).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": chave})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    parte = json.load(r)["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(parte["data"])
                m = re.search(r"rate=(\d+)", parte.get("mimeType", ""))
                taxa = int(m.group(1)) if m else 24000
                with wave.open(saida, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(taxa); w.writeframes(pcm)
                print(f"Audio gerado com {modelo}: {len(pcm)/2/taxa:.1f}s")
                return modelo
            except urllib.error.HTTPError as e:
                ultimo = f"{modelo}: HTTP {e.code} {e.read().decode()[:800]}"
                if e.code in (400, 404) or (e.code == 429 and "PerDay" in ultimo):
                    print("Passo para o proximo modelo:", ultimo[:300]); break
            except Exception as e:  # noqa
                ultimo = f"{modelo}: {e}"
            print("Falha TTS:", ultimo[:300]); time.sleep(40 * (tent + 1))
    raise RuntimeError("Nao consegui gerar o audio. " + str(ultimo))


def duracao(arq):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", arq],
                         capture_output=True, text=True).stdout
    return float(out.strip())


def norm(p):
    p = unicodedata.normalize("NFKD", p.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in p if not unicodedata.combining(c)))


def inicios_paragrafos(paragrafos, wav):
    """Segundo em que cada paragrafo comeca: o inicio de frase do Whisper que abre com a mesma palavra,
    mais perto da estimativa pela proporcao de palavras."""
    from faster_whisper import WhisperModel
    modelo = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    segs, _ = modelo.transcribe(wav, language="pt", word_timestamps=True, beam_size=5)
    ws = [w for sg in segs for w in sg.words if norm(w.word)]
    frases = []
    for k, w in enumerate(ws):
        pausa = w.start - ws[k - 1].end if k else 9
        prox = norm(ws[k + 1].word) if k + 1 < len(ws) else ""
        frases.append((w.start, norm(w.word), prox, pausa))
    tot = duracao(wav); n = [len(x.split()) for x in paragrafos]; tw = sum(n)
    inicios, ant = [0.0], 0.0
    for i in range(1, len(paragrafos)):
        est = 0.6 + (tot - 2.1) * sum(n[:i]) / tw
        pp = paragrafos[i].split(); p1, p2 = norm(pp[0]), norm(pp[1])
        cands = [t for t, w, x, pa in frases if t > ant + 2 and w == p1 and (x == p2 or pa > 0.3) and abs(t - est) < 12]
        if not cands:
            cands = [t for t, w, x, pa in frases if t > ant + 2 and pa > 0.4 and abs(t - est) < 8]
        t = min(cands, key=lambda x: abs(x - est)) if cands else est
        t = max(0.0, t - 0.25)
        inicios.append(t); ant = t
        print(f"Paragrafo {i+1}: {t:.1f}s (estimativa {est:.1f}s)")
    return inicios


def main(pasta):
    pasta = pasta.rstrip("/"); nome = os.path.basename(pasta)
    info = json.load(open(os.path.join(pasta, "jogos.json"), encoding="utf-8"))
    dados = json.load(open(os.path.join(pasta, "previsoes.json"), encoding="utf-8"))
    paragrafos = [re.sub(r"\s+", " ", p).strip() for p in
                  re.split(r"\n\s*\n", open(os.path.join(pasta, "narracao.txt"), encoding="utf-8").read()) if p.strip()]
    saida = os.path.join(RAIZ, "saida", nome); os.makedirs(saida, exist_ok=True)
    rel = [f"Video {nome}: {len(info)} jogos"]
    wav = None
    if os.environ.get("REUSAR_WAV"):
        wav = os.environ["REUSAR_WAV"]
        tempos = json.load(open(os.path.join(pasta, "tempos.json"), encoding="utf-8"))
        rel.append(f"Narracao reaproveitada ({duracao(wav):.0f} s)")
    elif os.environ.get("GEMINI_API_KEY"):
        if len(paragrafos) != len(info) + 2:
            raise SystemExit(f"narracao.txt tem {len(paragrafos)} paragrafos; esperado {len(info) + 2} (abertura + jogos + encerramento)")
        cfg = ler_config(); bruto = os.path.join(saida, "_bruto.wav"); wav = os.path.join(saida, f"{nome}.wav")
        # Narracao longa (> ~1000 palavras) faz o TTS pular trechos: gera em partes e junta (1 chamada por parte)
        grupos, atual = [], []
        for p in paragrafos:
            if atual and sum(len(x.split()) for x in atual + [p]) > int(os.environ.get("MAX_PALAVRAS_TTS", "1000")):
                grupos.append(atual); atual = []
            atual.append(p)
        grupos.append(atual)
        if len(grupos) == 1:
            modelo = gerar_audio("\n\n".join(paragrafos), cfg, bruto)
        else:
            partes = []
            for g, grupo in enumerate(grupos):
                arq = os.path.join(saida, f"_parte{g}.wav"); modelo = gerar_audio("\n\n".join(grupo), cfg, arq)
                with wave.open(arq) as w: taxa = w.getframerate(); partes.append(w.readframes(w.getnframes()))
                os.remove(arq)
            with wave.open(bruto, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(taxa)
                w.writeframes((b"\x00\x00" * int(taxa * 0.7)).join(partes))
            print(f"Narracao gerada em {len(grupos)} partes")
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", bruto, "-af",
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "adelay=600,apad=pad_dur=1.5,loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", "24000", "-ac", "1", wav])
        os.remove(bruto)
        try:
            ini = inicios_paragrafos(paragrafos, wav)
        except Exception as e:  # sem Whisper: divide pelo numero de palavras
            print("Alinhamento falhou, uso proporcao de palavras:", e)
            tw = sum(len(x.split()) for x in paragrafos); T = duracao(wav)
            ini = [T * sum(len(x.split()) for x in paragrafos[:i]) / tw for i in range(len(paragrafos))]
        tot = duracao(wav)
        cortes = ini[1:] + [tot]
        tempos = [cortes[0]] + [cortes[i + 1] - cortes[i] for i in range(len(info))] + [tot - cortes[len(info)]]
        rel.append(f"Narracao: {cfg.get('voz')} ({modelo}), {tot:.0f} s")
        json.dump([round(t, 3) for t in tempos], open(os.path.join(saida, "tempos.json"), "w"))
    else:
        tempos = [3.0] + [11.0] * len(info) + [3.0]
        rel.append("Sem GEMINI_API_KEY: video mudo")
    mp4 = os.path.join(saida, f"{nome}.mp4"); mudo = os.path.join(saida, "_mudo.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.W}x{R.H}",
                          "-r", str(R.FPS), "-i", "-", "-vf", "scale=3840:2160:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "18", "-pix_fmt", "yuv420p", mudo],
                         stdin=subprocess.PIPE)
    # Sem capa de abertura: o video ja comeca no card do 1o jogo, e a abertura e falada sobre ele.
    for k, (i, d) in enumerate(zip(info, dados)):
        espera = tempos[0] if k == 0 else 0.0
        for im in R.frames_for(i, d, tempos[k + 1] + espera, espera): p.stdin.write(im.tobytes())
        rel.append(f"{i['nome_casa']} x {i['nome_fora']}: {d['placar']} ({tempos[k + 1]:.1f} s)")
    fim = R.capa("Até a próxima!").tobytes()
    for _ in range(int(tempos[-1] * R.FPS)): p.stdin.write(fim)
    p.stdin.close(); p.wait()
    if wav:
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", mudo, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", mp4])
        os.remove(mudo)
    else:
        os.replace(mudo, mp4)
    open(os.path.join(saida, "relatorio.txt"), "w", encoding="utf-8").write("\n".join(rel) + "\n")
    print("\n".join(rel))


if __name__ == "__main__":
    main(sys.argv[1])
