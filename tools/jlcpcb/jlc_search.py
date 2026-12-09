#!/usr/bin/env python3
"""Query the live JLCPCB assembly parts catalogue.

Returns LCSC part number, MPN, Basic/Preferred/Extended class, real-time stock,
package and the spec-attribute string, for each keyword given.

    python jlc_search.py "INA849DR" "49.9R 0603 0.1%" "100nF 0603 X7R 50V"
    python jlc_search.py -n 30 "ferrite bead 0805"

Notes
-----
* This hits the same public endpoint the JLCPCB "add parts" dialog uses. It needs
  no API key, but it is undocumented and can change without warning.
* stockCount is what JLCPCB will actually assemble from, which is NOT the same as
  LCSC's retail stock. A part with LCSC stock but 0 here cannot be assembled.
* componentLibraryType "base" == Basic (no extended-part fee, always loaded).
  preferredComponentFlag == Preferred. Everything else is Extended.
* Search is keyword-based and fuzzy; always eyeball the MPN in the output rather
  than trusting the first row.
"""
import argparse, json, sys, io, urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

URL = ("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/"
       "selectSmtComponentList")


def search(keyword, page_size=12):
    req = urllib.request.Request(
        URL,
        data=json.dumps({"currentPage": 1, "pageSize": page_size,
                         "keyword": keyword, "searchSource": "search"}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=40).read())
    rows = (data.get("data", {}).get("componentPageInfo", {}).get("list") or [])
    out = []
    for c in rows:
        if c.get("componentLibraryType") == "base":
            cls = "Basic"
        elif c.get("preferredComponentFlag"):
            cls = "Preferred"
        else:
            cls = "Extended"
        out.append({
            "lcsc": c.get("componentCode"),
            "mpn": c.get("componentModelEn"),
            "brand": c.get("componentBrandEn"),
            "pkg": c.get("componentSpecificationEn") or "",
            "cls": cls,
            "stock": c.get("stockCount"),
            "desc": (c.get("describe") or c.get("componentTypeEn") or "")[:90],
            "url": c.get("lcscGoodsUrl") or "",
        })
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keywords", nargs="+")
    ap.add_argument("-n", "--num", type=int, default=12, help="rows per keyword")
    ap.add_argument("--json", action="store_true", help="emit raw JSON")
    ap.add_argument("--in-stock", action="store_true", help="hide stock==0 rows")
    args = ap.parse_args()

    for kw in args.keywords:
        rows = search(kw, args.num)
        if args.in_stock:
            rows = [r for r in rows if (r["stock"] or 0) > 0]
        if args.json:
            print(json.dumps({"keyword": kw, "results": rows}, ensure_ascii=False, indent=2))
            continue
        print("=" * 8, kw)
        if not rows:
            print("  (no results)")
        for r in rows:
            print(f"  {r['lcsc']:<12} {r['mpn']:<28} {r['cls']:<9} "
                  f"stk={str(r['stock']):<9} {r['pkg']:<18} | {r['desc']}")


if __name__ == "__main__":
    main()
