#!/usr/bin/env python3
"""Regrava so alguns trechos da narracao (1 chamada TTS). Uso: python scripts/tts_trechos.py trechos/<nome>.txt
Paragrafos separados por linha em branco; saida em saida/trechos-<nome>/<nome>.wav (a emenda no video e feita fora)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gerar as G
arq = sys.argv[1]; nome = os.path.splitext(os.path.basename(arq))[0]
pars = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", open(arq, encoding="utf-8").read()) if p.strip()]
saida = os.path.join(G.RAIZ, "saida", "trechos-" + nome); os.makedirs(saida, exist_ok=True)
G.gerar_audio("\n\n".join(pars), G.ler_config(), os.path.join(saida, nome + ".wav"))
open(os.path.join(saida, "relatorio.txt"), "w").write(f"{len(pars)} trechos regravados\n")
