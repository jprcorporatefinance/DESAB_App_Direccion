"""Modelo de cobranza en producción: entrena el ganador del backtest (HistGradientBoosting regresor) con TODA la historia
cuya etiqueta ya se conoce y puntúa las facturas abiertas, para que la Tesorería las proyecte por el modelo.

  cd C:\\Users\\j_p_r\\jpr\\DESAB_plataforma
  set PYTHONIOENCODING=utf-8 && python -X utf8 prediccion\\cobranza_produccion.py

Usa las mismas piezas que `cobranza_red.py` (carga, etiquetas, rasgos sin fuga, hiperparámetros y núcleo de residuos que
salieron del backtest en `datos/prediccion/cobranza_backtest.json`). Escribe `datos/prediccion/cobranza_modelo.json`:

* `facturas`: id_trans -> [atraso esperado en días sobre el vencimiento, porción que se espera en caja] de cada FC/ND
  con saldo al corte de los datos;
* `clientes`: id_cliente -> lo mismo, para las facturas emitidas después del corte (promedio ponderado de sus
  predicciones del último año);
* `global`: para un cliente sin historia;
* `nucleo`: 50 cuantiles de los residuos en validación (días), con los que cada factura se reparte en fechas;
* `backtest`: el error medido fuera de tiempo, para mostrarlo junto a la proyección.
Tarda ~5–10 min. Volver a correrlo cuando lleguen datos nuevos de ctacte_movs y cobranzas_aplicadas.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cobranza_red as cr  # noqa: E402

SALIDA = cr.RAIZ / "datos" / "prediccion" / "cobranza_modelo.json"
K = 20000.0                     # encogimiento de la porción en caja hacia la media (igual que el backtest)
ANIO = pd.Timedelta(days=365)


def main():
    t0 = time.time()
    bt = json.loads(cr.SALIDA.read_text(encoding="utf-8"))
    hp = bt["hiperparametros"]["hgb_regresor"]
    nucleo = bt["nucleo_residuos_validacion_dias"]["c_hgb_regresor"]
    corte = cr.FECHA_DATOS

    fac, ap = cr.cargar()
    fac, _ = cr.etiquetas(fac, ap)
    valida = fac.f_vto.notna() & fac.plazo.between(0, 540)
    f = cr.rasgos(fac[valida], ap)
    f = f[f.f_mov >= cr.INICIO_MODELO].reset_index(drop=True)

    train = f[(f.conocida_en <= corte) & (f.caja_win > 0)]
    tope = float(np.quantile(train.monto, 0.99))
    g_caja = float(f[f.conocida_en <= corte].caja_win.sum() / f[f.conocida_en <= corte].monto.sum())
    cr.log(f"entrenamiento {len(train):,} facturas ({train.monto.sum()/1e6:.0f} M USD) · porción en caja media {g_caja:.3f}")
    mdl = cr.hgb_reg(**hp).fit(train[cr.RASGOS].to_numpy(float), train.atraso_y,
                               sample_weight=cr.peso(train.caja_win, tope))

    # saldo de cada factura al corte: monto − todo lo aplicado antes (caja, NC, compensaciones)
    apl = ap[ap.f_cobranza < corte].groupby("id_dest").usd.sum()
    f["saldo"] = f.monto - f.id_trans.map(apl).fillna(0)
    f["atraso_pred"] = mdl.predict(f[cr.RASGOS].to_numpy(float))
    f["porcion"] = ((f.cli_caja_cerrada + K * g_caja) / (f.cli_monto_cerrado + K)).clip(0, 1)

    abiertas = f[(f.saldo > 1) & (f.f_vto >= corte - pd.Timedelta(days=200))]
    cr.log(f"abiertas al corte: {len(abiertas):,} ({abiertas.saldo.sum()/1e6:.1f} M USD)")

    ult = f[f.f_mov >= corte - ANIO]
    w = ult.monto.clip(upper=tope)
    cli = (ult.assign(w=w, wa=w * ult.atraso_pred).groupby("id_cliente")[["w", "wa"]].sum())
    cli["atraso"] = cli.wa / cli.w
    porc_cli = f.sort_values("f_mov").groupby("id_cliente").porcion.last()
    cli["porcion"] = porc_cli.reindex(cli.index)
    glob = [float(np.average(ult.atraso_pred, weights=w)), g_caja]

    r1 = lambda x: round(float(x), 1)
    r3 = lambda x: round(float(x), 3)
    sem = bt["modelos"]["c_hgb_regresor"]["semanal"]["total"]
    out = {
        "generado": dt.datetime.now().isoformat(timespec="seconds"),
        "script": "prediccion/cobranza_produccion.py",
        "modelo": "HistGradientBoosting regresor (ganador del backtest)",
        "fecha_datos": (corte - pd.Timedelta(days=1)).date().isoformat(),
        "n_entrenamiento": int(len(train)),
        "nucleo": nucleo,
        "global": [r1(glob[0]), r3(glob[1])],
        "facturas": {str(int(i)): [r1(a), r3(p)] for i, a, p in zip(abiertas.id_trans, abiertas.atraso_pred, abiertas.porcion)},
        "clientes": {str(int(i)): [r1(r.atraso), r3(r.porcion if pd.notna(r.porcion) else g_caja)] for i, r in cli.iterrows()},
        "backtest": {"wape_semanal": r3(sem["wape_semanal"]), "wape_13s": r3(sem["wape_13s_movil"]),
                     "sesgo": r3(sem["sesgo_total"]), "banda_13s_p10_p90": [r3(x) for x in sem["error_pct_13s_p10_p50_p90"][::2]],
                     "mae_dias": r1(bt["tabla_resumen"]["c_hgb_regresor"]["mae_dias"])},
        "abiertas": {"n": int(len(abiertas)), "usd": round(float(abiertas.saldo.sum())),
                     "atraso_pond": r1(np.average(abiertas.atraso_pred, weights=abiertas.saldo)),
                     "porcion_pond": r3(np.average(abiertas.porcion, weights=abiertas.saldo))},
        "tiempo_seg": round(time.time() - t0),
    }
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    cr.log(f"listo: {SALIDA} · {len(out['facturas']):,} facturas, {len(out['clientes']):,} clientes · {out['tiempo_seg']} s")


if __name__ == "__main__":
    main()
