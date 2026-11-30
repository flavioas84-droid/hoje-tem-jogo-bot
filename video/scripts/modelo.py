import pandas as pd, numpy as np, glob, json
from scipy.stats import poisson
from sklearn.ensemble import RandomForestRegressor

TIER = {'E0': 1, 'E1': 2, 'D1': 1, 'D2': 2}
CTRY = {'E0': 'ENG', 'E1': 'ENG', 'D1': 'GER', 'D2': 'GER'}
rows = []
for f in sorted(glob.glob('data/*.csv')):
    div, s = f.split('/')[-1][:-4].split('_')
    d = pd.read_csv(f, encoding='utf-8-sig', on_bad_lines='skip')
    d = d.dropna(subset=['FTHG', 'FTAG'])
    d['season'] = s
    d['Date'] = pd.to_datetime(d['Date'], dayfirst=True)
    for c in ['HxG', 'AxG']:
        if c not in d: d[c] = np.nan
    rows.append(d[['Div', 'season', 'Date', 'HomeTeam', 'AwayTeam', 'FTHG', 'FTAG', 'HxG', 'AxG', 'HS', 'AS', 'HST', 'AST', 'HC', 'AC']])
M = pd.concat(rows).sort_values('Date').reset_index(drop=True)
M['HxG'] = M['HxG'].fillna(M['HST'] * 0.3); M['AxG'] = M['AxG'].fillna(M['AST'] * 0.3)

# long format per team
L = []
for i, r in M.iterrows():
    L.append(dict(idx=i, Date=r.Date, team=r.HomeTeam, div=r.Div, season=r.season, home=1, gf=r.FTHG, ga=r.FTAG, xgf=r.HxG, xga=r.AxG, sf=r.HS, sa=r.AS, cf=r.HC, ca=r.AC))
    L.append(dict(idx=i, Date=r.Date, team=r.AwayTeam, div=r.Div, season=r.season, home=0, gf=r.FTAG, ga=r.FTHG, xgf=r.AxG, xga=r.HxG, sf=r.AS, sa=r.HS, cf=r.AC, ca=r.HC))
T = pd.DataFrame(L).sort_values(['team', 'Date'])
STATS = ['gf', 'ga', 'xgf', 'xga', 'sf', 'sa', 'cf', 'ca']
N = 10
for c in STATS:
    T['r_' + c] = T.groupby('team')[c].transform(lambda x: x.shift(1).rolling(N, min_periods=5).mean())
T['r_gf_sd'] = T.groupby('team')['gf'].transform(lambda x: x.shift(1).rolling(N, min_periods=5).std())

# tier gap: teams that changed tier between consecutive seasons, compare per-game rates
tg = T.groupby(['team', 'season', 'div'])[['gf', 'ga', 'xgf', 'xga', 'cf', 'ca']].mean().reset_index()
tg['tier'] = tg['div'].map(TIER)
ratios = []
for team, g in tg.groupby('team'):
    g = g.sort_values('season')
    for a, b in zip(g.itertuples(), g.iloc[1:].itertuples()):
        if a.tier == 2 and b.tier == 1:
            ratios.append([b.gf / a.gf, b.ga / a.ga, b.cf / a.cf, b.ca / a.ca])
        if a.tier == 1 and b.tier == 2:
            ratios.append([a.gf / b.gf, a.ga / b.ga, a.cf / b.cf, a.ca / b.ca])
R = np.nanmedian(np.array(ratios), axis=0)  # tier2 stats -> tier1 equivalent
print('tier-gap ratios (gf, ga, cf, ca) from', len(ratios), 'teams:', R.round(2))

feat_cols = ['r_' + c for c in STATS]
H = T[T.home == 1].set_index('idx')[feat_cols + ['div']].add_prefix('h_')
A = T[T.home == 0].set_index('idx')[feat_cols].add_prefix('a_')
D = M.join(H).join(A).dropna(subset=['h_r_gf', 'a_r_gf', 'HC', 'AC'])
X = D[['h_' + c for c in feat_cols] + ['a_' + c for c in feat_cols]].values
models = {}
for tgt in ['FTHG', 'FTAG']:
    models[tgt] = RandomForestRegressor(400, min_samples_leaf=20, random_state=1, n_jobs=-1).fit(X, D[tgt])
models['COR'] = RandomForestRegressor(400, min_samples_leaf=20, random_state=1, n_jobs=-1).fit(X, D.HC + D.AC)
print('treino:', len(D), 'jogos')
lg = M.groupby('Div')[['FTHG', 'FTAG']].mean()

def last(team):
    r = T[T.team == team].iloc[-N:]
    v = {c: r[c].mean() for c in STATS}
    v['gf_sd'] = r['gf'].std(); v['div'] = r['div'].iloc[-1]
    return v

def adjust(v, opp_tier):
    v = dict(v); t = TIER[v['div']]
    if t == 2 and opp_tier == 1:
        v['gf'] *= R[0]; v['xgf'] *= R[0]; v['sf'] *= R[0]; v['ga'] *= R[1]; v['xga'] *= R[1]; v['sa'] *= R[1]; v['cf'] *= R[2]; v['ca'] *= R[3]
    return v

def predict(home, away, neutral_div=None):
    h, a = last(home), last(away)
    th, ta = TIER[h['div']], TIER[a['div']]
    h2, a2 = adjust(h, ta), adjust(a, th)
    x = np.array([[h2[c] for c in STATS] + [a2[c] for c in STATS]])
    rf = {k: m.predict(x)[0] for k, m in models.items()}
    sd = {k: np.std([t.predict(x)[0] for t in m.estimators_]) for k, m in models.items()}
    ref = 'D1' if CTRY[h['div']] == 'GER' else 'E0'
    lh, la = lg.loc[ref, 'FTHG'], lg.loc[ref, 'FTAG']
    avg = (lh + la) / 2
    # classic Poisson strength (mix goals and xG)
    att_h = (0.5 * h2['gf'] + 0.5 * h2['xgf']) / avg; def_a = (0.5 * a2['ga'] + 0.5 * a2['xga']) / avg
    att_a = (0.5 * a2['gf'] + 0.5 * a2['xgf']) / avg; def_h = (0.5 * h2['ga'] + 0.5 * h2['xga']) / avg
    pl_h, pl_a = lh * att_h * def_a, la * att_a * def_h
    lam_h = 0.5 * pl_h + 0.5 * rf['FTHG']; lam_a = 0.5 * pl_a + 0.5 * rf['FTAG']
    g = np.arange(8)
    P = np.outer(poisson.pmf(g, lam_h), poisson.pmf(g, lam_a))
    i, j = np.unravel_index(P.argmax(), P.shape)
    tot = np.add.outer(g, g)
    out = dict(home=home, away=away, lam_h=round(lam_h, 2), lam_a=round(lam_a, 2),
               placar=f'{i} x {j}', p_placar=round(P[i, j] * 100),
               p_casa=round(np.tril(P, -1).sum() * 100), p_empate=round(np.trace(P) * 100), p_fora=round(np.triu(P, 1).sum() * 100),
               gols=round(lam_h + lam_a, 1), p_3mais=round(P[tot >= 3].sum() * 100), p_ambos=round((1 - poisson.pmf(0, lam_h)) * (1 - poisson.pmf(0, lam_a)) * 100),
               esc=round(rf['COR'], 1), esc_sd=round(sd['COR'] + 0.0, 1),
               sd_gols_casa=round(h['gf_sd'], 2), sd_gols_fora=round(a['gf_sd'], 2),
               top3=[(f'{a_} x {b_}', round(P[a_, b_] * 100)) for a_, b_ in zip(*np.unravel_index(np.argsort(P, None)[::-1][:3], P.shape))])
    # corners spread: RF tree spread + residual sd of training
    resid = np.std((D.HC + D.AC) - models['COR'].oob_prediction_) if hasattr(models['COR'], 'oob_prediction_') else 3.3
    out['esc_faixa'] = f"{int(round(rf['COR'] - 1.5))} a {int(round(rf['COR'] + 1.5))}"
    out['p_esc_9mais'] = round((1 - poisson.cdf(8, rf['COR'])) * 100)
    return out

jogos = [('Coventry', 'Ipswich'), ('Holstein Kiel', 'FC Koln'), ('Stuttgart', 'Dresden'), ('Bayern Munich', 'Hertha'), ("M'gladbach", 'Darmstadt')]
res = [predict(*j) for j in jogos]
for r in res: print(json.dumps(r, ensure_ascii=False, default=str))
json.dump(res, open('previsoes.json', 'w'), ensure_ascii=False, default=lambda o: o.item() if hasattr(o, 'item') else str(o), indent=1)
