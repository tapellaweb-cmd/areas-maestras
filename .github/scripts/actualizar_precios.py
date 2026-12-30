#!/usr/bin/env python3
"""Precio base en USD -> pesos con el dólar oficial (venta), aplicado en Systeme.
Sin SYSTEME_API_KEY: simulacro (solo imprime). Con --descubrir: lista productos de Systeme.
Uso: python3 actualizar_precios.py [--descubrir] [--forzar]
"""
import json, os, sys, urllib.request, datetime

API = "https://api.systeme.io/api"
UMBRAL = 0.01  # no cambia el precio si el dólar se movió menos de 1%
PLANES = {
    "3m": {"usd": 45, "nombre": "Mentoría 3 meses + curso + ebook", "desc": "Mentoria 3 meses AM", "producto": 3457837},
    "1a": {"usd": 120, "nombre": "Mentoría 1 año + curso + ebook", "desc": "Mentoria 12 meses AM", "producto": 3503558},
    "i3m": {"usd": 1800, "nombre": "Mentoría individual 3 meses", "desc": "Mentoria individual 3m", "producto": 3527824},
    "i1m": {"usd": 800, "nombre": "Mentoría individual 1 mes", "desc": "Mentoria individual 1m", "producto": 3536709},
}
TOPE_MP = 4_000_000  # Mercado Pago en Systeme no acepta pagos únicos mayores
JSON_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "precios.json")
KEY = os.environ.get("SYSTEME_API_KEY")


def http(method, url, body=None, key=None, ctype="application/json"):
    h = {"accept": "application/json", "content-type": ctype, "User-Agent": "precios-am"}
    if key:
        h["X-API-Key"] = key
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, h, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode()
        return json.loads(t) if t else {}


def money(n):
    return "{:,.2f}".format(n).replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    if "--descubrir" in sys.argv:
        r = http("GET", API + "/payment/digital-products?limit=100", key=KEY)
        items = r.get("items") or r.get("hydra:member") or r.get("member") or []
        for p in items:
            print(p.get("id"), p.get("name"), p.get("pricePlans"))
        if not items:
            print("sin productos; respuesta:", json.dumps(r)[:300])
        return
    estado = json.load(open(JSON_PATH))
    tasa = float(http("GET", "https://dolarapi.com/v1/dolares/oficial")["venta"])
    for k, p in PLANES.items():
        ars = round(p["usd"] * tasa, 2)
        viejo = estado["planes"][k]["ars"]
        cambio = abs(ars - viejo) / viejo
        print(f"{k}: US${p['usd']} x {tasa} = ${money(ars)} (aplicado ${money(viejo)}, {cambio:.2%})")
        if cambio < UMBRAL and "--forzar" not in sys.argv:
            continue
        if ars > TOPE_MP:
            print(f"  SUPERA el tope de Mercado Pago (${money(TOPE_MP)}): no se cambia")
            continue
        if not KEY or not p["producto"]:
            print("  simulacro: no se cambia nada en Systeme")
            continue
        plan = http("POST", API + "/payment/price-plans", {
            "name": p["nombre"], "innerName": f"{p['nombre']} US${p['usd']} · ${money(ars)}",
            "statementDescriptor": p["desc"], "type": "one_shot", "amount": round(ars * 100),
            "currency": "ars", "category": "digital", "taxBehavior": "exclusive"}, KEY)
        http("PATCH", f"{API}/payment/digital-products/{p['producto']}", {"pricePlans": [plan["id"]]},
             KEY, "application/merge-patch+json")
        estado["planes"][k] = {"usd": p["usd"], "ars": ars, "plan_id": plan["id"]}
        print(f"  aplicado: plan {plan['id']}")
    estado["tasa"] = tasa
    estado["actualizado"] = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")
    json.dump(estado, open(JSON_PATH, "w"), indent=1)


if __name__ == "__main__":
    main()
