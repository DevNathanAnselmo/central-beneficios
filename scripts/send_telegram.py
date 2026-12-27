"""Notificador seletivo via Telegram (maximo 5 alertas por patrulha)."""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ_BR = ZoneInfo("America/Sao_Paulo")
ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
CATALOG_PATH = ROOT_DIR / "data" / "benefits.json"
HISTORY_PATH = ROOT_DIR / "data" / "alert_history.json"
MAX_ALERTS = 5
MAX_MESSAGE_LEN = 3900

EVENT_PRIORITY = {
    "charge_risk_24h": 0,
    "expiring_24h": 1,
    "tier_s_new": 2,
}


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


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


def load_history(path: Path) -> dict:
    if not path.exists():
        return {"sent": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sent"), list):
            return data
    except Exception:
        pass
    return {"sent": []}


def save_history(path: Path, history: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(history, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def build_alert_key(item: dict, event: str) -> str:
    if event == "tier_s_new":
        return f"{item['id']}::{event}"
    date_ref = item.get("renewal_alert_at") if event == "charge_risk_24h" else item.get("expires_at")
    day_part = (str(date_ref or "")[:10]) or datetime.now(TZ_BR).strftime("%Y-%m-%d")
    return f"{item['id']}::{event}::{day_part}"


def select_alerts(items: list[dict], history: dict, now_br: datetime) -> list[dict]:
    already_sent = {entry.get("key") for entry in history.get("sent", []) if isinstance(entry, dict)}
    candidates: list[dict] = []

    for item in items:
        if item.get("status") == "arquivado":
            continue

        alerts_meta = item.get("alerts") or {}
        exp_dt = parse_iso_dt(item.get("expires_at"))
        ren_dt = parse_iso_dt(item.get("renewal_alert_at"))

        chosen_event: str | None = None
        reason = ""
        suppress_keys: list[str] = []

        # Prioridade 1: risco de cobrança / renovação automática em <= 24h
        if ren_dt is not None and timedelta(0) < (ren_dt - now_br) <= timedelta(hours=24):
            chosen_event = "charge_risk_24h"
            hours = max(1, int((ren_dt - now_br).total_seconds() // 3600))
            reason = f"Risco de cobrança ou renovação em ~{hours}h"
            suppress_keys.append(build_alert_key(item, "tier_s_new"))
        elif (
            exp_dt is not None
            and timedelta(0) < (exp_dt - now_br) <= timedelta(hours=24)
            and alerts_meta.get("auto_renew") == "sim"
        ):
            chosen_event = "charge_risk_24h"
            hours = max(1, int((exp_dt - now_br).total_seconds() // 3600))
            reason = f"Renovação automática prevista em ~{hours}h"
            suppress_keys.append(build_alert_key(item, "tier_s_new"))
        # Prioridade 2: vencimento em <= 24h
        elif exp_dt is not None and timedelta(0) < (exp_dt - now_br) <= timedelta(hours=24):
            chosen_event = "expiring_24h"
            hours = max(1, int((exp_dt - now_br).total_seconds() // 3600))
            reason = f"Expira em ~{hours}h"
            suppress_keys.append(build_alert_key(item, "tier_s_new"))
        # Prioridade 3: novo benefício nível S
        elif item.get("tier") == "S" and item.get("status") in {"ativo", "expirando", "permanente"}:
            chosen_event = "tier_s_new"
            reason = "Novo destaque nível S confirmado"

        if not chosen_event:
            continue

        key = build_alert_key(item, chosen_event)
        if key in already_sent:
            continue

        candidates.append(
            {
                "key": key,
                "suppress_keys": [k for k in suppress_keys if k not in already_sent and k != key],
                "event": chosen_event,
                "reason": reason,
                "item": item,
            }
        )

    candidates.sort(
        key=lambda c: (
            EVENT_PRIORITY.get(c["event"], 9),
            parse_iso_dt(c["item"].get("expires_at")) or datetime.max.replace(tzinfo=TZ_BR),
            c["item"]["name"].lower(),
        )
    )
    return candidates[:MAX_ALERTS]


def tri_label(val: str) -> str:
    return {"sim": "sim", "nao": "não", "nao_verificado": "não verificado"}.get(val, "não verificado")


def format_entry_block(idx: int, entry: dict) -> str:
    event_titles = {
        "charge_risk_24h": "Risco de cobrança (24h)",
        "expiring_24h": "Vence em breve (24h)",
        "tier_s_new": "Destaque S confirmado",
    }
    item = entry["item"]
    alerts = item.get("alerts") or {}
    name = html.escape(item["name"])
    provider = html.escape(item["provider"])
    tier = html.escape(item["tier"])
    reason = html.escape(entry["reason"])
    summary = html.escape(item["benefit_summary"])
    url = html.escape(item["official_url"])
    card_txt = tri_label(alerts.get("requires_card", "nao_verificado"))
    renew_txt = tri_label(alerts.get("auto_renew", "nao_verificado"))
    br_txt = tri_label(alerts.get("works_in_brazil", "nao_verificado"))
    tag = event_titles.get(entry["event"], "Alerta")

    parts = [
        f"{idx}. <b>[{tier}] {name}</b> ({provider})",
        f"{tag}: {reason}",
        summary,
        f"Cartão: {card_txt} · Renovação: {renew_txt} · Brasil: {br_txt}",
    ]
    if alerts.get("privacy_note"):
        note = html.escape(str(alerts["privacy_note"])[:220])
        parts.append(f"Privacidade: {note}")
    parts.append(f'<a href="{url}">Fonte oficial</a>')
    return "\n".join(parts)


def format_messages(selected: list[dict]) -> list[str]:
    header = f"<b>Central de Benefícios — {len(selected)} alerta(s)</b>"
    blocks = [format_entry_block(idx, entry) for idx, entry in enumerate(selected, start=1)]

    chunks: list[str] = []
    current = header
    for block in blocks:
        candidate = f"{current}\n\n{block}"
        if len(candidate) <= MAX_MESSAGE_LEN:
            current = candidate
        else:
            chunks.append(current)
            current = block
    if current:
        chunks.append(current)
    return chunks


def send_telegram_html(token: str, chat_id: str, text: str) -> None:
    endpoint = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode(
        {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": "true",
        }
    ).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(2):
        req = urllib.request.Request(endpoint, data=data, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                if not body.get("ok"):
                    raise RuntimeError(f"Telegram recusou envio: {body.get('description', 'erro desconhecido')}")
                return
        except urllib.error.HTTPError as exc:
            err_msg = exc.read().decode("utf-8", errors="replace")
            if exc.code >= 500 and attempt == 0:
                last_err = exc
                time.sleep(2)
                continue
            raise RuntimeError(f"HTTP {exc.code} ao enviar para o Telegram: {err_msg}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            if attempt == 0:
                time.sleep(2)
                continue
    raise RuntimeError(f"Falha de rede ao enviar para o Telegram: {last_err}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Envia alertas seletivos (máx. 5) para o Telegram.")
    parser.add_argument("--dry-run", action="store_true", help="Mostra alertas elegíveis sem enviar nem salvar histórico.")
    parser.add_argument("--test", action="store_true", help="Envia uma mensagem simples de teste para o Telegram.")
    args = parser.parse_args()

    load_dotenv(ENV_PATH)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if args.test:
        if not token or not chat_id:
            print("TELEGRAM_NOT_CONFIGURED: preencha TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID no arquivo .env.")
            return 0
        send_telegram_html(
            token,
            chat_id,
            "<b>Central de Benefícios</b>\nTeste de conexão concluído com sucesso.",
        )
        print("OK: mensagem de teste enviada para o Telegram.")
        return 0

    if not CATALOG_PATH.exists():
        print(f"ERRO: catálogo não encontrado: {CATALOG_PATH}", file=sys.stderr)
        return 1

    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items = payload.get("benefits", [])
    history = load_history(HISTORY_PATH)
    now_br = datetime.now(TZ_BR)

    selected = select_alerts(items, history, now_br)

    if args.dry_run:
        print(f"DRY-RUN: {len(selected)} alerta(s) elegível(is) (limite={MAX_ALERTS})")
        for entry in selected:
            item = entry["item"]
            extra = f" [suprime: {', '.join(entry['suppress_keys'])}]" if entry["suppress_keys"] else ""
            print(f"  - [{item['tier']}] {item['id']} ({entry['event']}): {entry['reason']}{extra}")
        return 0

    if not selected:
        print("SILENT: nenhum novo destaque S, vencimento <=24h ou risco de cobrança <=24h.")
        return 0

    if not token or not chat_id:
        print(
            f"TELEGRAM_NOT_CONFIGURED: {len(selected)} alerta(s) prontos, mas .env ainda não foi configurado."
        )
        return 0

    chunks = format_messages(selected)
    for chunk in chunks:
        send_telegram_html(token, chat_id, chunk)

    sent_at = now_br.isoformat(timespec="seconds")
    for entry in selected:
        history["sent"].append(
            {
                "key": entry["key"],
                "id": entry["item"]["id"],
                "event": entry["event"],
                "sent_at": sent_at,
            }
        )
        # Evita envio duplicado de tier_s_new depois de já avisar vencimento/cobrança
        for s_key in entry["suppress_keys"]:
            history["sent"].append(
                {
                    "key": s_key,
                    "id": entry["item"]["id"],
                    "event": "suppressed_by_urgent",
                    "sent_at": sent_at,
                }
            )
    history["sent"] = history["sent"][-300:]
    save_history(HISTORY_PATH, history)
    print(f"OK: {len(selected)} alerta(s) enviado(s) ao Telegram em {len(chunks)} mensagem(ns).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
