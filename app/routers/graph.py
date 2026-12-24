"""Infrastructure graph: domains, IPs, payment identifiers and complaints."""
import json

from fastapi import APIRouter, Depends

from ..config import DEMO_DIR
from ..db import get_db, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["graph"])


def _seed():
    path = DEMO_DIR / "graph.json"
    return json.loads(path.read_text()) if path.exists() else {"redirects": [], "cluster": {}, "complaint_nodes": 9}


@router.get("/graph")
def get_graph(user: dict = Depends(officer("read graph")), conn=Depends(get_db)):
    seed = _seed()
    nodes, edges, seen = [], [], set()

    def node(node_id, label, kind, **extra):
        if node_id in seen:
            return
        seen.add(node_id)
        nodes.append({"id": node_id, "label": label, "type": kind, **extra})

    def edge(source, target, kind, **extra):
        key = (source, target, kind)
        if key in seen:
            return
        seen.add(key)
        edges.append({"source": source, "target": target, "type": kind, **extra})

    domain_rows = rows(conn, """
        SELECT d.domain, d.resolved_ip, d.nameserver, d.hosting, s.risk_level, s.risk_percentage
        FROM domains d LEFT JOIN scores s ON s.domain = d.domain ORDER BY d.domain""")
    for d in domain_rows:
        node(d["domain"], d["domain"], "domain", status_risk=d["risk_level"])

    by_ip, by_ns = {}, {}
    for d in domain_rows:
        if d["resolved_ip"]:
            by_ip.setdefault(d["resolved_ip"], []).append(d["domain"])
            node(d["resolved_ip"], d["resolved_ip"], "ip", hosting=nv(d["hosting"]))
            edge(d["domain"], d["resolved_ip"], "shared_hosting")
        if d["nameserver"]:
            by_ns.setdefault(d["nameserver"], []).append(d["domain"])

    for ns, members in by_ns.items():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                edge(members[i], members[j], "shared_nameserver", nameserver=ns)

    for redirect in seed.get("redirects", []):
        edge(redirect["from"], redirect["to"], "redirect", note=redirect.get("note", ""))

    payments = {}
    for p in rows(conn, "SELECT domain, identifier, identifier_type FROM payment_findings "
                        "WHERE identifier IS NOT NULL AND identifier != ''"):
        payments.setdefault(p["identifier"], set()).add(p["domain"])
        node(p["identifier"], p["identifier"], "payment", identifier_type=nv(p["identifier_type"]))
        edge(p["domain"], p["identifier"], "payment_use")

    complaint_rows = rows(conn, """
        SELECT id, domain, received_date FROM complaints
        WHERE domain IS NOT NULL AND domain != ''
        ORDER BY received_date DESC, id LIMIT ?""", (int(seed.get("complaint_nodes", 9)),))
    for c in complaint_rows:
        node(c["id"], c["id"], "complaint", received_date=c["received_date"])
        edge(c["id"], c["domain"], "reported_on")

    for p in rows(conn, """
        SELECT i.complaint_id, i.normalised_value FROM indicators i
        WHERE i.type = 'UPI ID' AND i.complaint_id IN
          (SELECT id FROM complaints ORDER BY received_date DESC, id LIMIT ?)""",
                  (int(seed.get("complaint_nodes", 9)),)):
        if p["normalised_value"] in payments:
            edge(p["complaint_id"], p["normalised_value"], "payment_use")

    cluster_seed = seed.get("cluster", {})
    cluster = None
    if cluster_seed:
        members = cluster_seed.get("domains", [])
        pcts = [d["risk_percentage"] for d in domain_rows
                if d["domain"] in members and d["risk_percentage"] is not None]
        risks = [d["risk_level"] for d in domain_rows if d["domain"] in members and d["risk_level"]]
        order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        cluster = {
            "id": cluster_seed.get("id"),
            "domains": members,
            "ip": cluster_seed.get("ip"),
            "nameserver": cluster_seed.get("nameserver"),
            "payment_identifiers": cluster_seed.get("payment_identifiers", []),
            "case_id": cluster_seed.get("case_id"),
            "risk_percentage": max(pcts) if pcts else "not available",
            "risk_level": max(risks, key=lambda r: order.get(r, 0)) if risks else "not available",
            "members": [n["id"] for n in nodes
                        if n["type"] in ("domain", "ip", "payment") and
                        (n["id"] in members or n["id"] == cluster_seed.get("ip")
                         or n["id"] in cluster_seed.get("payment_identifiers", []))],
        }

    counts = {
        "domains": sum(1 for n in nodes if n["type"] == "domain"),
        "ips": sum(1 for n in nodes if n["type"] == "ip"),
        "payment_identifiers": sum(1 for n in nodes if n["type"] == "payment"),
        "complaints": sum(1 for n in nodes if n["type"] == "complaint"),
    }
    return {"nodes": nodes, "edges": edges, "counts": counts, "cluster": cluster,
            "edge_types": ["shared_hosting", "shared_nameserver", "redirect", "payment_use",
                           "reported_on"]}
