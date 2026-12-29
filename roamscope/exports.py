"""CSV export shared by CLI and desktop."""
import csv
import os

def export_csv(db_path, out_dir, base, ap_names=None):
    """Dump samples/roams/scans tables to CSV (plus AP-name columns)."""
    import sqlite3
    ap_names = ap_names or {}
    db = sqlite3.connect(db_path)
    paths = []

    def ap_name(bssid):
        return ap_names.get((bssid or "").lower(), "")

    for table, extra_cols in (("samples", ["ap_name"]),
                              ("roams", ["from_ap_name", "to_ap_name"]),
                              ("scans", ["ap_name"])):
        cur = db.execute("SELECT * FROM %s ORDER BY id" % table)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        path = os.path.join(out_dir, "%s-%s.csv" % (base, table))
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols + extra_cols)
            for row in rows:
                d = dict(zip(cols, row))
                if table == "roams":
                    extra = [ap_name(d.get("from_bssid")), ap_name(d.get("to_bssid"))]
                else:
                    extra = [ap_name(d.get("bssid"))]
                w.writerow(list(row) + extra)
        paths.append(path)
    db.close()
    return paths

