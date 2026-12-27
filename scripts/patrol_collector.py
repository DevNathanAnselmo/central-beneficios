"""Coletor ao vivo de fontes oficiais abertas e checador de links (stdlib Python)."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ_BR = ZoneInfo("America/Sao_Paulo")
ROOT_DIR = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT_DIR / "data" / "benefits.json"
SIGNALS_PATH = ROOT_DIR / "data" / "live_signals.json"
LOG_PATH = ROOT_DIR / "data" / "patrol_log.json"

UA = "CentralBeneficiosBot/1.0 (+https://github.com/DevNathanAnselmo/central-beneficios)"


def atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def fetch_json(url: str, timeout: int = 15) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_openrouter_free() -> dict:
    try:
        data = fetch_json("https://openrouter.ai/api/v1/models")
        models = data.get("data", []) if isinstance(data, dict) else []
        free = []
        for m in models:
            pricing = m.get("pricing") or {}
            if str(pricing.get("prompt")) == "0" and str(pricing.get("completion")) == "0":
                free.append(m.get("id", ""))
        return {
            "ok": True,
            "free_count": len(free),
            "sample": sorted(x for x in free if x)[:8],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:180]}


def check_kilo_free() -> dict:
    try:
        data = fetch_json("https://ai-gateway.kilo.ai/api/v1/models")
        models = data.get("data", []) if isinstance(data, dict) else []
        free = []
        for m in models:
            mid = str(m.get("id", ""))
            pricing = m.get("pricing") or {}
            if (
                str(pricing.get("prompt")) == "0" and str(pricing.get("completion")) == "0"
            ) or mid.endswith(":free") or mid == "kilo-auto/free":
                free.append(mid)
        return {
            "ok": True,
            "free_count": len(free),
            "sample": sorted(set(free))[:8],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:180]}


def check_epic_free_games() -> dict:
    url = (
        "https://store-site-backend-static.ak.epicgames.com/"
        "freeGamesPromotions?locale=pt-BR&country=BR&allowCountries=BR"
    )
    try:
        data = fetch_json(url)
        elements = (
            data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])
            if isinstance(data, dict)
            else []
        )
        active = []
        now_br = datetime.now(TZ_BR)
        for el in elements:
            promos = (el.get("promotions") or {}).get("promotionalOffers") or []
            for group in promos:
                for offer in group.get("promotionalOffers") or []:
                    pct = (offer.get("discountSetting") or {}).get("discountPercentage")
                    if pct != 0:
                        continue
                    end_raw = offer.get("endDate")
                    start_raw = offer.get("startDate")
                    if not end_raw:
                        continue
                    start_dt = datetime.fromisoformat(start_raw.replace("Z", "+00:00")).astimezone(TZ_BR) if start_raw else None
                    end_dt = datetime.fromisoformat(end_raw.replace("Z", "+00:00")).astimezone(TZ_BR)
                    if (start_dt is None or start_dt <= now_br) and end_dt > now_br:
                        slug = el.get("productSlug") or el.get("urlSlug") or ""
                        active.append(
                            {
                                "title": el.get("title"),
                                "end_at": end_dt.isoformat(timespec="seconds"),
                                "url": "https://store.epicgames.com/pt-BR/free-games",
                                "slug": slug,
                            }
                        )
        return {"ok": True, "active_free_games": active}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:180]}


def check_github_free_llm_repo() -> dict:
    try:
        commits = fetch_json("https://api.github.com/repos/open-free-llm-api/awesome-freellm-apis/commits?per_page=3")
        out = []
        if isinstance(commits, list):
            for c in commits:
                commit_obj = c.get("commit") or {}
                out.append(
                    {
                        "repo": "open-free-llm-api/awesome-freellm-apis",
                        "sha": str(c.get("sha", ""))[:7],
                        "date": (commit_obj.get("author") or {}).get("date"),
                        "message": str(commit_obj.get("message", "")).splitlines()[0][:100],
                    }
                )
        return {"ok": True, "recent_commits": out}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:180]}


def probe_url(url: str, timeout: int = 10) -> dict:
    browser_ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    attempts = [
        ("HEAD", UA),
        ("GET", browser_ua),
    ]
    for method, agent in attempts:
        req = urllib.request.Request(url, method=method, headers={"User-Agent": agent})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return {"status": resp.status, "state": "ok"}
        except urllib.error.HTTPError as exc:
            if exc.code in (405, 404, 403, 400) and method == "HEAD":
                continue
            if exc.code in (401, 403, 429):
                return {"status": exc.code, "state": "blocked"}
            if exc.code in (404, 410):
                return {"status": exc.code, "state": "broken"}
            return {"status": exc.code, "state": "warn"}
        except Exception as exc:
            if method == "HEAD":
                continue
            return {"status": None, "state": "error", "error": str(exc)[:120]}
    return {"status": None, "state": "warn"}


def check_catalog_links() -> dict:
    if not CATALOG_PATH.exists():
        return {"ok": False, "checked": 0, "broken": [], "blocked": []}
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    broken = []
    blocked = []
    ok_count = 0
    for item in payload.get("benefits", []):
        if item.get("status") == "arquivado":
            continue
        res = probe_url(item["official_url"])
        if res["state"] == "ok":
            ok_count += 1
        elif res["state"] == "broken":
            broken.append({"id": item["id"], "url": item["official_url"], "status": res["status"]})
        else:
            blocked.append({"id": item["id"], "url": item["official_url"], "status": res["status"], "state": res["state"]})
    return {
        "ok": len(broken) == 0,
        "checked": ok_count + len(broken) + len(blocked),
        "ok_count": ok_count,
        "broken": broken,
        "blocked": blocked,
    }


def append_patrol_log(entry: dict) -> None:
    if LOG_PATH.exists():
        try:
            data = json.loads(LOG_PATH.read_text(encoding="utf-8"))
            runs = data.get("runs", []) if isinstance(data, dict) else []
        except Exception:
            runs = []
    else:
        runs = []
    runs.insert(0, entry)
    atomic_write_json(LOG_PATH, {"runs": runs[:30]})


def main() -> int:
    parser = argparse.ArgumentParser(description="Coleta sinais oficiais ao vivo e testa links do catálogo.")
    parser.add_argument("--save", action="store_true", help="Grava data/live_signals.json e adiciona entrada em data/patrol_log.json.")
    parser.add_argument("--source-label", default="manual", help="Origem da execução (manual, antigravity, github-actions).")
    args = parser.parse_args()

    now_br = datetime.now(TZ_BR)
    openrouter = check_openrouter_free()
    kilo = check_kilo_free()
    epic = check_epic_free_games()
    gh_repo = check_github_free_llm_repo()
    links = check_catalog_links()

    signals = {
        "collected_at": now_br.isoformat(timespec="seconds"),
        "source": args.source_label,
        "openrouter": openrouter,
        "kilo": kilo,
        "epic": epic,
        "github_free_llm": gh_repo,
        "links": links,
    }

    if args.save:
        atomic_write_json(SIGNALS_PATH, signals)
        summary_parts = []
        if openrouter.get("ok"):
            summary_parts.append(f"OpenRouter: {openrouter['free_count']} modelos grátis")
        if kilo.get("ok"):
            summary_parts.append(f"Kilo: {kilo['free_count']} modelos grátis")
        if epic.get("ok"):
            titles = ", ".join(g["title"] for g in epic.get("active_free_games", [])) or "nenhum ativo"
            summary_parts.append(f"Epic: {titles}")
        summary_parts.append(f"Links: {links['ok_count']}/{links['checked']} OK ({len(links['broken'])} quebrados)")
        append_patrol_log(
            {
                "at": now_br.isoformat(timespec="seconds"),
                "source": args.source_label,
                "summary": " · ".join(summary_parts),
                "broken_links": len(links["broken"]),
                "openrouter_free": openrouter.get("free_count"),
                "kilo_free": kilo.get("free_count"),
                "epic_games": [g["title"] for g in epic.get("active_free_games", [])] if epic.get("ok") else [],
            }
        )

    print(json.dumps(signals, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
