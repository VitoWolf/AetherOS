#!/usr/bin/env python3
"""Create a locally reassemblable Aether ISO delivery in bounded-size parts.

Each part is at most 500 MiB. No archiver, network client or administrator
privilege is needed by the generated Windows script. This generator never
overwrites a delivery directory and streams data through a 4 MiB buffer.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

PART_SIZE = 500 * 1024 * 1024
BUFFER_SIZE = 4 * 1024 * 1024


WINDOWS_TEMPLATE = r"""@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Crea ISO Aether
rem No elevated privileges, PowerShell, download or external archiver.
rem Delayed expansion is disabled so directory names containing ! stay intact.
pushd "%~dp0"
if errorlevel 1 goto :folder_error
set "AETHER_OUTPUT=@@OUTPUT@@"
set "AETHER_PARTIAL=@@OUTPUT@@.partiale"
if exist "%AETHER_OUTPUT%" goto :output_exists
if exist "%AETHER_PARTIAL%" goto :partial_exists
if not exist "%SystemRoot%\System32\certutil.exe" goto :tools_missing
if not exist "%SystemRoot%\System32\findstr.exe" goto :tools_missing

echo Verifico le parti. Attendere...
@@CHECKS@@
echo.
echo Ricompongo la ISO in un file temporaneo. Le parti restano intatte.
rem /-Y refuses silent replacement even if COPYCMD was set by the user.
rem Redirecting input prevents an overwrite prompt from accepting input.
copy /b /-Y @@PARTS@@ "%AETHER_PARTIAL%" <nul
if errorlevel 1 goto :copy_error

echo.
echo Verifico SHA-256 della ISO completa. Attendere...
call :verify "%AETHER_PARTIAL%" "@@HASH@@"
if errorlevel 1 goto :failed
if exist "%AETHER_OUTPUT%" goto :output_exists
rem REN publishes the checked file in the same directory; it cannot replace
rem an existing destination file. No second full-size copy is created.
ren "%AETHER_PARTIAL%" "%AETHER_OUTPUT%"
if errorlevel 1 goto :rename_error
echo.
echo ISO pronta e SHA-256 verificato:
echo "%AETHER_OUTPUT%"
echo SHA-256: @@HASH@@
echo Le parti non sono state eliminate.
popd
pause
exit /b 0

:verify
if not exist "%~1" (
    echo ERRORE: manca il file "%~1".
    echo Scarica tutte le parti nella stessa cartella dello script.
    exit /b 1
)
"%SystemRoot%\System32\certutil.exe" -hashfile "%~1" SHA256 2>nul | "%SystemRoot%\System32\findstr.exe" /I /X /C:"%~2" >nul
if errorlevel 1 (
    echo ERRORE: SHA-256 non corrispondente o file non leggibile: "%~1".
    echo Controlla il download e il nome esatto del file indicato.
    exit /b 1
)
echo Verifica riuscita: "%~1"
exit /b 0

:output_exists
echo ERRORE: esiste gia "%AETHER_OUTPUT%". Non verra sovrascritta.
goto :failed
:partial_exists
echo ERRORE: esiste gia "%AETHER_PARTIAL%". Non verra sovrascritto.
goto :failed
:tools_missing
echo ERRORE: certutil.exe o findstr.exe non sono disponibili in Windows.
goto :failed
:copy_error
echo ERRORE: copia non riuscita. Controlla spazio libero e accesso alla cartella.
goto :failed
:rename_error
echo ERRORE: rinomina non riuscita. Il file .partiale verificato e conservato.
goto :failed
:failed
echo.
echo Nessuna parte e stata eliminata. Un eventuale .partiale e conservato.
echo Per riprovare, controlla il problema e rimuovi solo il .partiale incompleto.
popd
pause
exit /b 1
:folder_error
echo ERRORE: impossibile aprire la cartella dello script.
pause
exit /b 1
"""


SHELL_TEMPLATE = r"""#!/bin/sh
# Reassemble with standard Linux/GNU coreutils. No root or network needed.
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
export LC_ALL=C
aether_directory=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
cd -- "$aether_directory"
aether_output='@@OUTPUT@@'
aether_partial='@@OUTPUT@@.partiale'

fail() {
    printf 'ERRORE: %s\n' "$*" >&2
    printf 'Le parti e un eventuale file .partiale sono conservati.\n' >&2
    exit 1
}
exists() { [ -e "$1" ] || [ -L "$1" ]; }
verify() {
    aether_file=$1
    aether_expected=$2
    [ -f "$aether_file" ] || fail "Manca il file: $aether_file"
    aether_actual=$(sha256sum -- "$aether_file") || fail "File non leggibile: $aether_file"
    aether_actual=${aether_actual%% *}
    [ "$aether_actual" = "$aether_expected" ] || fail "SHA-256 non corrispondente: $aether_file"
    printf 'Verifica riuscita: %s\n' "$aether_file"
}
for aether_tool in sha256sum cat mv; do
    command -v "$aether_tool" >/dev/null 2>&1 || fail "Programma richiesto non disponibile: $aether_tool"
done
exists "$aether_output" && fail "La ISO esiste gia e non verra sovrascritta: $aether_output"
exists "$aether_partial" && fail "Il file temporaneo esiste gia e non verra sovrascritto: $aether_partial"

printf 'Verifico le parti. Attendere...\n'
@@CHECKS@@
printf '\nRicompongo la ISO. Le parti restano intatte...\n'
umask 077
# Noclobber creates the temporary file without replacing an existing file.
if ! (set -C; cat @@PARTS@@ > "$aether_partial"); then
    fail 'Copia non riuscita: controlla spazio libero e accesso alla cartella.'
fi
printf '\nVerifico SHA-256 della ISO completa. Attendere...\n'
verify "$aether_partial" '@@HASH@@'
exists "$aether_output" && fail "La ISO e comparsa durante la copia: $aether_output"
# Both files are in this directory: GNU mv uses a same-filesystem rename.
# -n forbids overwrites, and -T forbids treating a new destination as a folder.
mv -n -T -- "$aether_partial" "$aether_output" || fail 'Rinomina non riuscita.'
exists "$aether_partial" && fail 'La destinazione esiste: rinomina rifiutata.'
[ -f "$aether_output" ] || fail 'La ISO finale non e disponibile.'
printf '\nISO pronta e SHA-256 verificato: %s\n' "$aether_output"
printf 'SHA-256: @@HASH@@\nLe parti non sono state eliminate.\n'
"""


def write_new(path: Path, content: str, *, windows: bool = False, executable: bool = False) -> None:
    data = content.replace("\n", "\r\n").encode("ascii") if windows else content.encode("utf-8")
    with path.open("xb") as stream:
        stream.write(data)
    path.chmod(0o755 if executable else 0o644)


def create(iso: Path, directory: Path, expected_sha256: str | None = None) -> dict:
    iso = iso.resolve(strict=True)
    if not iso.is_file():
        raise ValueError("La sorgente deve essere un file ISO regolare")
    # Generated command arguments are intentionally fixed ASCII basenames.
    # Directory paths may contain spaces and !; no path is passed through CALL.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.iso", iso.name):
        raise ValueError("Il nome ISO deve contenere solo lettere ASCII, cifre, punti, trattini e underscore")
    initial = iso.stat()
    part_count = (initial.st_size + PART_SIZE - 1) // PART_SIZE
    if not 1 <= part_count <= 99:
        raise ValueError("La ISO deve essere non vuota e contenuta in massimo 99 parti da 500 MiB")
    if expected_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("SHA-256 atteso non valido: servono 64 caratteri esadecimali minuscoli")
    directory = directory.resolve()
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("La directory di consegna esiste gia: nessun file verra sovrascritto")
    directory.parent.mkdir(parents=True, exist_ok=True)
    # The shell verification later needs another ISO-sized temporary file.
    if shutil.disk_usage(directory.parent).free < initial.st_size * 2 + 64 * 1024 * 1024:
        raise OSError("Spazio insufficiente per parti e verifica della ricomposizione")
    directory.mkdir(mode=0o755)
    whole_hash = hashlib.sha256()
    parts = []
    with iso.open("rb") as source:
        for index in range(1, part_count + 1):
            name = iso.name + f".part{index:02d}"
            part_hash = hashlib.sha256()
            written = 0
            with (directory / name).open("xb") as destination:
                while written < PART_SIZE:
                    block = source.read(min(BUFFER_SIZE, PART_SIZE - written))
                    if not block:
                        break
                    destination.write(block)
                    part_hash.update(block)
                    whole_hash.update(block)
                    written += len(block)
            parts.append({"file": name, "bytes": written, "sha256": part_hash.hexdigest()})
            print(f"Creata parte {index}/{part_count}: {name} ({written} byte)", flush=True)
        if source.read(1):
            raise RuntimeError("La sorgente e cresciuta durante la suddivisione")
    final = iso.stat()
    if (initial.st_dev, initial.st_ino, initial.st_size, initial.st_mtime_ns) != (
            final.st_dev, final.st_ino, final.st_size, final.st_mtime_ns):
        raise RuntimeError("La sorgente e cambiata durante la suddivisione")
    digest = whole_hash.hexdigest()
    if sum(part["bytes"] for part in parts) != initial.st_size or any(not part["bytes"] for part in parts):
        raise RuntimeError("Dimensioni delle parti incoerenti")
    if expected_sha256 is not None and digest != expected_sha256:
        raise RuntimeError("La ISO sorgente non corrisponde allo SHA-256 atteso; consegna interrotta")

    windows_checks = "\n".join(
        f'call :verify "{part["file"]}" "{part["sha256"]}"\nif errorlevel 1 goto :failed'
        for part in parts)
    shell_checks = "\n".join(f'verify \'{part["file"]}\' \'{part["sha256"]}\'' for part in parts)
    windows_parts = "+".join(f'"{part["file"]}"' for part in parts)
    shell_parts = " ".join(f"'{part['file']}'" for part in parts)
    replacements = {"@@OUTPUT@@": iso.name, "@@HASH@@": digest}
    windows = WINDOWS_TEMPLATE.replace("@@CHECKS@@", windows_checks).replace("@@PARTS@@", windows_parts)
    shell = SHELL_TEMPLATE.replace("@@CHECKS@@", shell_checks).replace("@@PARTS@@", shell_parts)
    for token, value in replacements.items():
        windows = windows.replace(token, value)
        shell = shell.replace(token, value)
    write_new(directory / "Crea-ISO-Aether.cmd", windows, windows=True)
    write_new(directory / "Crea-ISO-Aether.sh", shell, executable=True)
    sums = "".join(part["sha256"] + "  " + part["file"] + "\n" for part in parts)
    sums += digest + "  " + iso.name + "\n"
    write_new(directory / "SHA256SUMS.txt", sums)
    rows = "\n".join(f'| `{part["file"]}` | {part["bytes"]:,} |' for part in parts)
    instructions = f"""# Ricomporre la ISO {iso.name}

La ISO è divisa in **{part_count} parti** per consentire il download. Tutte sono
necessarie: una singola parte non è avviabile e non va scritta sulla chiavetta.

| File da scaricare | Dimensione in byte |
| --- | ---: |
{rows}

## Windows 10 / 11

1. Metti tutte le parti e **Crea-ISO-Aether.cmd** nella stessa cartella.
   Mantieni i nomi esatti; evita suffissi aggiunti dal browser come `(1)`.
2. Assicurati di avere **spazio libero pari alla dimensione della ISO completa**
   oltre allo spazio già occupato dalle parti.
3. Fai doppio clic su **Crea-ISO-Aether.cmd** e attendi tutte le verifiche.
   Non servono amministratore, PowerShell, rete o programmi aggiuntivi.
4. Quando compare **ISO pronta e SHA-256 verificato**, trovi nella stessa
   cartella **{iso.name}**, pronto per il tuo programma di creazione USB.

Lo script usa i comandi integrati di Windows: copia binaria, certutil, findstr
e rinomina. È stato controllato nel codice; **l'esecuzione su Windows non è
stata collaudata**. Lo script shell seguente è l'alternativa per Linux.

## Linux

Metti tutte le parti e **Crea-ISO-Aether.sh** nella stessa cartella. Dal
terminale di quella cartella esegui:

```sh
sh ./Crea-ISO-Aether.sh
```

Sono sufficienti shell e GNU coreutils (`sha256sum`, `cat`, `mv`), normalmente
presenti nelle distribuzioni Linux. Non servono root o accesso alla rete.

## Controlli ed errori

Gli script verificano ogni parte, ricompongono in un file **.partiale** e
verificano lo SHA-256 completo prima della rinomina nello stesso filesystem.
Non sovrascrivono una ISO o un .partiale già presenti e non eliminano le parti.
In caso di errore, leggi il nome indicato: riscarica l'eventuale parte corrotta
o mancante. Per riprovare dopo una copia interrotta, elimina **solo** il relativo
file .partiale incompleto, dopo averne controllato il nome. Conserva una ISO
già verificata; spostala se vuoi ripetere la ricomposizione.

Dimensione della ISO completa: **{initial.st_size:,} byte**.

SHA-256 atteso:

```text
{digest}
```

**SHA256SUMS.txt** contiene i checksum di tutte le parti e della ISO completa.
La ricomposizione non cambia il contenuto o lo stato di release candidate del
sistema. Per versione ed esiti del collaudo, consulta il rapporto allegato alla
release scaricata.
"""
    write_new(directory / "LEGGIMI-Ricomposizione.md", instructions)
    return {"iso": iso.name, "iso_bytes": initial.st_size, "sha256": digest,
            "parts": parts, "windows_runtime_tested": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iso", type=Path)
    parser.add_argument("directory", type=Path, help="Nuova directory della consegna; non deve esistere")
    parser.add_argument("--expected-sha256", help="Hash atteso della ISO sorgente")
    args = parser.parse_args()
    try:
        result = create(args.iso, args.directory, args.expected_sha256)
    except (OSError, ValueError, RuntimeError) as error:
        print("ERRORE: " + str(error), file=sys.stderr)
        print("Nessun file preesistente e stato sovrascritto; eventuali parti nuove sono conservate.", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
