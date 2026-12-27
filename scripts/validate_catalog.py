"""Validador, deduplicador e normalizador do catalogo data/benefits.json."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse, urlunparse
from zoneinfo import ZoneInfo

TZ_BR = ZoneInfo("America/Sao_Paulo")
ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = ROOT_DIR / "data" / "benefits.json"

VALID_CATEGORIES = {
    "apis-ia",
    "assinaturas-ia",
    "gpu-nuvem",
    "hospedagem-dominio",
    "software-licenca",
    "cupons-outros",
}
VALID_TIERS = {"S", "A", "B", "C"}
VALID_STATUSES = {"ativo", "expirando", "permanente", "resgatado", "arquivado"}
VALID_CONFIDENCE = {"alta", "media"}
VALID_TRI = {"sim", "nao", "nao_verificado"}
VALID_SOURCE_TYPES = {"oficial", "comunidade", "github", "reddit", "x", "linux-do", "v2ex", "blog"}

REQUIRED_FIELDS = {
    "id",
    "name",
    "provider",
    "category",
    "tier",
    "tier_reason",
    "status",
    "is_new_today",
    "in_collection",
    "benefit_summary",
    "verified_value",
    "expires_at",
    "expires_label",
    "conditions",
    "official_url",
    "sources",
    "last_verified_at",
    "first_seen_at",
    "confidence",
    "alerts",
    "redeemed_at",
    "renewal_alert_at",
}
REQUIRED_ALERT_KEYS = {
    "requires_card",
    "auto_renew",
    "requires_id_kyc",
    "works_in_brazil",
    "new_user_only",
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,79}$")
TIER_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3}


def normalize_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"
    query = parsed.query
    return urlunparse((scheme, netloc, path, "", query, ""))


def parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_BR)
    return dt.astimezone(TZ_BR)


def validate_item(item: object, idx: int) -> list[str]:
    errors: list[str] = []
    prefix = f"item[{idx}]"
    if not isinstance(item, dict):
        return [f"{prefix}: deve ser um objeto JSON."]

    item_id = item.get("id", f"idx-{idx}")
    prefix = f"item[{idx}]({item_id})"

    missing = sorted(REQUIRED_FIELDS - set(item.keys()))
    if missing:
        errors.append(f"{prefix}: campos obrigatórios ausentes: {', '.join(missing)}")

    if not isinstance(item.get("id"), str) or not ID_RE.match(item.get("id", "")):
        errors.append(f"{prefix}: 'id' inválido (use slug kebab-case minúsculo).")

    for str_field in (
        "name",
        "provider",
        "tier_reason",
        "benefit_summary",
        "verified_value",
        "expires_label",
        "conditions",
        "official_url",
        "last_verified_at",
        "first_seen_at",
    ):
        if str_field in item and (not isinstance(item[str_field], str) or not item[str_field].strip()):
            errors.append(f"{prefix}: '{str_field}' deve ser texto não vazio.")

    if item.get("category") not in VALID_CATEGORIES:
        errors.append(f"{prefix}: 'category' inválida ({item.get('category')!r}).")
    if item.get("tier") not in VALID_TIERS:
        errors.append(f"{prefix}: 'tier' inválida ({item.get('tier')!r}).")
    if item.get("status") not in VALID_STATUSES:
        errors.append(f"{prefix}: 'status' inválido ({item.get('status')!r}).")
    if item.get("confidence") not in VALID_CONFIDENCE:
        errors.append(f"{prefix}: 'confidence' inválida ({item.get('confidence')!r}).")

    for bool_field in ("is_new_today", "in_collection"):
        if bool_field in item and not isinstance(item[bool_field], bool):
            errors.append(f"{prefix}: '{bool_field}' deve ser booleano.")

    official_url = str(item.get("official_url") or "").strip()
    if not official_url.startswith("https://"):
        errors.append(f"{prefix}: 'official_url' deve começar com https://.")

    sources = item.get("sources")
    if not isinstance(sources, list) or len(sources) == 0:
        errors.append(f"{prefix}: 'sources' deve ser uma lista com ao menos 1 fonte.")
    else:
        for s_idx, src in enumerate(sources):
            if not isinstance(src, dict):
                errors.append(f"{prefix}: sources[{s_idx}] deve ser objeto.")
                continue
            if not str(src.get("title") or "").strip():
                errors.append(f"{prefix}: sources[{s_idx}].title ausente.")
            s_url = str(src.get("url") or "").strip()
            if not s_url.startswith("https://"):
                errors.append(f"{prefix}: sources[{s_idx}].url deve começar com https://.")
            s_type = src.get("type")
            if s_type not in VALID_SOURCE_TYPES:
                errors.append(f"{prefix}: sources[{s_idx}].type inválido ({s_type!r}).")

    for dt_field in ("expires_at", "last_verified_at", "first_seen_at", "redeemed_at", "renewal_alert_at"):
        val = item.get(dt_field)
        if val is not None:
            try:
                parse_iso_dt(val)
            except Exception:
                errors.append(f"{prefix}: '{dt_field}' não é ISO-8601 válido ({val!r}).")

    alerts = item.get("alerts")
    if not isinstance(alerts, dict):
        errors.append(f"{prefix}: 'alerts' deve ser objeto.")
    else:
        missing_alerts = sorted(REQUIRED_ALERT_KEYS - set(alerts.keys()))
        if missing_alerts:
            errors.append(f"{prefix}: alerts ausentes: {', '.join(missing_alerts)}")
        for k in REQUIRED_ALERT_KEYS:
            if k in alerts and alerts[k] not in VALID_TRI:
                errors.append(f"{prefix}: alerts.{k} inválido ({alerts[k]!r}).")
        p_note = alerts.get("privacy_note")
        if p_note is not None and not isinstance(p_note, str):
            errors.append(f"{prefix}: alerts.privacy_note deve ser string ou null.")

    return errors


def normalize_and_dedupe(items: list[dict], now_br: datetime) -> tuple[list[dict], dict]:
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    deduped_items: list[dict] = []
    removed_dupes: list[str] = []
    auto_archived: list[str] = []
    auto_expiring: list[str] = []

    today_br = now_br.date()

    # Mantém a versão verificada mais recentemente em caso de duplicata
    ordered = sorted(
        items,
        key=lambda x: parse_iso_dt(x.get("last_verified_at")) or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )

    for raw in ordered:
        item = dict(raw)
        item_id = item["id"].strip()
        norm_url = normalize_url(item["official_url"])

        if item_id in seen_ids or norm_url in seen_urls:
            removed_dupes.append(item_id)
            continue

        seen_ids.add(item_id)
        seen_urls.add(norm_url)

        first_seen_dt = parse_iso_dt(item.get("first_seen_at"))
        item["is_new_today"] = bool(first_seen_dt and first_seen_dt.date() == today_br)

        expires_dt = parse_iso_dt(item.get("expires_at"))
        current_status = item.get("status", "ativo")

        if expires_dt is not None:
            remaining = expires_dt - now_br
            if remaining.total_seconds() <= 0:
                if current_status != "arquivado":
                    auto_archived.append(item_id)
                item["status"] = "arquivado"
            elif remaining <= timedelta(days=7) and current_status not in {"resgatado", "arquivado"}:
                if current_status != "expirando":
                    auto_expiring.append(item_id)
                item["status"] = "expirando"
            elif current_status == "expirando" and remaining > timedelta(days=7):
                item["status"] = "ativo"

        deduped_items.append(item)

    deduped_items.sort(
        key=lambda x: (
            0 if x["status"] != "arquivado" else 1,
            TIER_ORDER.get(x["tier"], 9),
            parse_iso_dt(x.get("expires_at")) or datetime.max.replace(tzinfo=TZ_BR),
            x["name"].lower(),
        )
    )

    changes = {
        "removed_dupes": removed_dupes,
        "auto_archived": auto_archived,
        "auto_expiring": auto_expiring,
    }
    return deduped_items, changes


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


def build_summary(items: list[dict], now_br: datetime) -> dict:
    active = [i for i in items if i["status"] != "arquivado"]
    tier_counts = {t: sum(1 for i in active if i["tier"] == t) for t in ("S", "A", "B", "C")}
    expiring_24h = []
    charge_risk_24h = []
    new_tier_s = []

    for item in active:
        exp_dt = parse_iso_dt(item.get("expires_at"))
        ren_dt = parse_iso_dt(item.get("renewal_alert_at"))
        if item["tier"] == "S" and item.get("is_new_today"):
            new_tier_s.append(item["id"])
        if exp_dt is not None and timedelta(0) < (exp_dt - now_br) <= timedelta(hours=24):
            expiring_24h.append(item["id"])
            if item.get("alerts", {}).get("auto_renew") == "sim":
                charge_risk_24h.append(item["id"])
        if ren_dt is not None and timedelta(0) < (ren_dt - now_br) <= timedelta(hours=24):
            if item["id"] not in charge_risk_24h:
                charge_risk_24h.append(item["id"])

    return {
        "total": len(items),
        "active": len(active),
        "new_today": sum(1 for i in active if i.get("is_new_today")),
        "permanente": sum(1 for i in active if i["status"] == "permanente"),
        "expirando": sum(1 for i in active if i["status"] == "expirando"),
        "resgatado": sum(1 for i in active if i["status"] == "resgatado"),
        "arquivado": sum(1 for i in items if i["status"] == "arquivado"),
        "tiers_active": tier_counts,
        "br_sim": sum(1 for i in active if i["alerts"]["works_in_brazil"] == "sim"),
        "sem_cartao": sum(1 for i in active if i["alerts"]["requires_card"] == "nao"),
        "nao_verificado_br": sum(1 for i in active if i["alerts"]["works_in_brazil"] == "nao_verificado"),
        "candidates": {
            "charge_risk_24h": charge_risk_24h,
            "expiring_24h": expiring_24h,
            "new_tier_s": new_tier_s,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida e normaliza data/benefits.json")
    parser.add_argument("--path", type=Path, default=DEFAULT_CATALOG, help="Caminho do catálogo JSON.")
    parser.add_argument("--fix", action="store_true", help="Regrava o catálogo normalizado e deduplicado.")
    parser.add_argument("--summary", action="store_true", help="Exibe resumo estatístico ao final.")
    args = parser.parse_args()

    if not args.path.exists():
        print(f"ERRO: catálogo não encontrado: {args.path}", file=sys.stderr)
        return 1

    try:
        payload = json.loads(args.path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERRO: falha ao ler JSON ({exc})", file=sys.stderr)
        return 1

    if not isinstance(payload, dict) or not isinstance(payload.get("benefits"), list):
        print("ERRO: JSON raiz deve ser um objeto com a lista 'benefits'.", file=sys.stderr)
        return 1

    items = payload["benefits"]
    all_errors: list[str] = []
    for idx, item in enumerate(items):
        all_errors.extend(validate_item(item, idx))

    if all_errors:
        print(f"FALHA DE VALIDAÇÃO ({len(all_errors)} erro(s)):", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    now_br = datetime.now(TZ_BR)
    normalized, changes = normalize_and_dedupe(items, now_br)

    # Verifica duplicatas quando não usa --fix
    if not args.fix and changes["removed_dupes"]:
        print(
            f"FALHA: duplicatas encontradas ({', '.join(changes['removed_dupes'])}). Rode com --fix para remover.",
            file=sys.stderr,
        )
        return 1

    if args.fix:
        meta = dict(payload.get("meta") or {})
        meta.setdefault("timezone", "America/Sao_Paulo")
        meta.setdefault("schedule_label", "08:00, 14:00 e 20:00 (Brasília)")
        meta["schema_version"] = 1
        meta["last_patrol_at"] = meta.get("last_patrol_at") or now_br.isoformat(timespec="seconds")
        meta["total_verified"] = sum(1 for i in normalized if i["status"] != "arquivado")
        updated_payload = {
            "meta": meta,
            "benefits": normalized,
        }
        atomic_write_json(args.path, updated_payload)

    warnings: list[str] = []
    for item in normalized:
        if item["status"] == "arquivado":
            continue
        parsed = urlparse(item["official_url"])
        if parsed.path in ("", "/"):
            warnings.append(f"URL genérica (raiz): {item['id']} -> {item['official_url']}")

    print(f"OK: {len(normalized)} benefício(s) válidos em {args.path.name}")
    if any(changes.values()):
        print(
            f"Normalização: duplicados removidos={len(changes['removed_dupes'])}, "
            f"arquivados={len(changes['auto_archived'])}, "
            f"marcados expirando={len(changes['auto_expiring'])}"
        )
    if warnings:
        print(f"Avisos ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")

    if args.summary:
        print(json.dumps(build_summary(normalized, now_br), ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
