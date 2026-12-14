#!/usr/bin/env python3
"""
Standalone CLI worker per controllo aggiornamenti Mastercom e invio notifiche push OneSignal.

Pensato per girare gratuitamente su GitHub Actions (.github/workflows/push-notifications.yml)
così da azzerare completamente (0 ms) il consumo di Fluid Active CPU in background su Vercel.
"""

import argparse
import json
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="EduTrack Push Notification Worker")
    parser.add_argument("--force", action="store_true", help="Ignora quiet hours e intervallo minimo tra sync")
    parser.add_argument(
        "--min-interval",
        type=int,
        default=int(os.environ.get("CRON_MIN_INTERVAL_SECONDS", "1200")),
        help="Intervallo minimo in secondi tra due controlli dello stesso account (default: 1200s)",
    )
    args = parser.parse_args()

    if not (
        os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
        or os.environ.get("FIREBASE_CREDENTIALS_JSON")
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    ):
        msg = (
            "[cron_worker] FIREBASE_SERVICE_ACCOUNT_JSON non configurato nei GitHub Secrets. "
            "Aggiungi FIREBASE_SERVICE_ACCOUNT_JSON, ONESIGNAL_APP_ID e ONESIGNAL_REST_KEY "
            "in Settings -> Secrets and variables -> Actions per attivare il worker su GitHub Actions."
        )
        print(msg)
        step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if step_summary:
            try:
                with open(step_summary, "a", encoding="utf-8") as fh:
                    fh.write(f"### ⚠️ Configurazione richiesta\n{msg}\n")
            except Exception:
                pass
        return 0

    from app import run_push_updates_check

    result = run_push_updates_check(
        force=args.force,
        respect_quiet_hours=not args.force,
        min_sync_interval=0 if args.force else args.min_interval,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("success", False) else 1


if __name__ == "__main__":
    sys.exit(main())
