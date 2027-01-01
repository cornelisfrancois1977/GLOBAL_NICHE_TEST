#!/usr/bin/env python3
"""Synchronise à sens unique les fichiers clés du bot vers Google Drive (sans .git/).

Secrets / variables d'environnement :
  GDRIVE_SERVICE_ACCOUNT_JSON : contenu JSON complet de la clé de compte de service Google Cloud
  GDRIVE_FOLDER_ID            : ID du dossier Google Drive cible (ex. Bot_1_Weather)

Si GDRIVE_SERVICE_ACCOUNT_JSON n'est pas défini, le script quitte proprement (code 0)
afin de ne jamais faire échouer les workflows existants.
"""
import json
import os
import sys
from pathlib import Path

FILES_TO_SYNC = [
    "polymarket_agent_llm_arena.py",
    "shared_bot_rules.py",
    "data/report.md",
    "state/polymarket_state.json",
]

MIME_TYPES = {
    ".py": "text/x-python",
    ".md": "text/markdown",
    ".json": "application/json",
}


def main() -> int:
    sa_raw = os.environ.get("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip()
    folder_id = os.environ.get("GDRIVE_FOLDER_ID", "").strip()
    if not sa_raw:
        print("[GDRIVE-SYNC] Secret GDRIVE_SERVICE_ACCOUNT_JSON absent : synchronisation ignorée.")
        return 0
    if not folder_id:
        print("[GDRIVE-SYNC] GDRIVE_FOLDER_ID absent : synchronisation ignorée.")
        return 0

    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = service_account.Credentials.from_service_account_info(
        json.loads(sa_raw),
        scopes=["https://www.googleapis.com/auth/drive"],
    )
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)

    for rel in FILES_TO_SYNC:
        path = Path(rel)
        if not path.is_file():
            continue
        remote_name = path.name
        mime = MIME_TYPES.get(path.suffix.lower(), "application/octet-stream")
        query = (
            f"'{folder_id}' in parents and name = '{remote_name}' and trashed = false"
        )
        res = (
            drive.files()
            .list(q=query, fields="files(id, name)", pageSize=5, supportsAllDrives=True, includeItemsFromAllDrives=True)
            .execute()
        )
        existing = res.get("files", [])
        media = MediaFileUpload(str(path), mimetype=mime, resumable=False)

        if existing:
            fid = existing[0]["id"]
            drive.files().update(
                fileId=fid,
                media_body=media,
                supportsAllDrives=True,
            ).execute()
            print(f"[GDRIVE-SYNC] Mis à jour : {rel} -> {remote_name} ({fid})")
        else:
            meta = {"name": remote_name, "parents": [folder_id]}
            created = (
                drive.files()
                .create(body=meta, media_body=media, fields="id", supportsAllDrives=True)
                .execute()
            )
            print(f"[GDRIVE-SYNC] Créé : {rel} -> {remote_name} ({created['id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
