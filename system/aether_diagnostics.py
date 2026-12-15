#!/usr/bin/python3 -I
"""Aurora: bounded local diagnostics and explainable suggestions, on demand.

No network calls, resident agent, administrator privileges or system changes.
Only explicitly selected report fields leave the existing maintenance helpers.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import concurrent.futures
import datetime
import json
import math
import os
from pathlib import Path
import subprocess

SAFE_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"}
VERSION = "1.0.0-rc.4+aurora.1"
MAX_OUTPUT = 2 * 1024 * 1024
CAPABILITIES = (
    ("steam", "Steam", ("/usr/games/steam", "/usr/bin/steam")),
    ("wine", "Wine", ("/usr/bin/wine",)),
    ("gamemode", "GameMode", ("/usr/bin/gamemoderun",)),
    ("mangohud", "MangoHud", ("/usr/bin/mangohud",)),
    ("vulkan", "Vulkan tools", ("/usr/bin/vulkaninfo",)),
    ("firmware", "fwupd", ("/usr/bin/fwupdmgr",)),
    ("connect", "KDE Connect", ("/usr/bin/kdeconnect-app",)),
    ("passwords", "KWallet Manager", ("/usr/bin/kwalletmanager6", "/usr/bin/kwalletmanager5")),
    ("backup", "rsync", ("/usr/bin/rsync",)),
    ("archive", "Ark", ("/usr/bin/ark",)),
)


def command(args, timeout=7):
    """Never include command stderr, usernames or paths in a shareable report."""
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                env=SAFE_ENV, stdin=subprocess.DEVNULL, check=False)
        if result.returncode:
            return {"error": "component-failed", "exit_code": result.returncode}
        if len(result.stdout) > MAX_OUTPUT:
            return {"error": "component-output-limit"}
        value = json.loads(result.stdout)
        return value if isinstance(value, dict) else {"error": "invalid-component-response"}
    except subprocess.TimeoutExpired:
        return {"error": "component-timeout"}
    except (OSError, ValueError):
        return {"error": "component-unavailable"}


def selected(value, schema):
    """A positive field allowlist, including nested objects and list entries."""
    if isinstance(schema, dict):
        source = value if isinstance(value, dict) else {}
        return {key: selected(source[key], shape) for key, shape in schema.items() if key in source}
    if isinstance(schema, list):
        return [selected(item, schema[0]) for item in value[:256]] if isinstance(value, list) else []
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return value[:256] if isinstance(value, str) else None


def fields(*names):
    return dict.fromkeys(names, True)


BATTERY = fields("present", "count", "percent", "health_percent", "power_w", "charge_power_w", "energy_now_wh",
                 "energy_full_wh", "energy_full_design_wh", "estimated_hours", "status")
HARDWARE = {**fields("vendor", "model", "virtualization", "cpu_idle_driver", "driver_binding_verified", "physical_compatibility_verified"),
            "devices": [fields("category", "vendor_id", "device_id", "driver", "driver_bound", "runtime_status", "runtime_policy")]}


def redact_maintenance(value):
    """Discard disk/backup paths, private repositories, logs and unknown fields."""
    schema = {
        **fields("schema_version", "version"),
        "storage": fields("root_filesystem", "is_live", "total_gib", "available_gib", "used_gib"),
        "security": fields("secure_boot", "kernel_lockdown"),
        "updates": {**fields("available", "upgrade_allowed", "last_refresh_utc", "authentication_checks_disabled", "aether_release_repository"),
                    "repository": fields("channel", "fingerprint")},
        "restart": fields("level", "required", "recommended", "certainty"),
        "automation": {**fields("mode", "enabled", "reboot_automatically"), "settings": fields("mode", "enabled")},
        "recovery": fields("available", "rollback_available", "state", "from_version", "to_version", "scope"),
        "snapshots": fields("supported", "count", "rollback_available"),
        "preflight": {**fields("allowed", "available_gib", "minimum_battery_percent", "package_database_checked"),
                      "battery": fields("present", "percent", "power_source")},
        "release": {"manifest": fields("version", "name", "base", "channel"),
                    "components": [fields("name", "version", "status")]},
        "history": {"count": True, "items": [fields("id", "operation", "status", "started_at_utc", "finished_at_utc", "phase",
                                                      "package_count", "packages_verified", "snapshot_id", "aether_version")]},
    }
    result = selected(value, schema)
    if isinstance(value, dict) and "error" in value:
        result["available"] = False
    if "history" in result:
        result["history"]["details_redacted"] = True
    return result


def redact_power(value):
    result = selected(value, {
        **fields("schema_version", "version"), "hardware": HARDWARE,
        "status": {
            **fields("profile", "power_source", "timestamp_utc"), "battery": BATTERY,
            "memory": fields("total_mib", "available_mib", "used_mib", "swap_total_mib", "swap_used_mib"),
            "cpu": fields("driver", "governor", "epp", "platform_profile"),
            "thermal": fields("available", "cpu_max_c"),
            "backend": {**fields("name", "available", "version", "conflict_check_available"), "conflicts": [True]},
            "sleep": fields("current_mode", "hibernate_available"),
            "capabilities": fields("epp", "platform_profile", "rapl", "rapl_present", "hibernate"),
            "pressure": {"available": True, "memory": {"some": fields("avg10_percent", "avg60_percent", "avg300_percent")}},
        },
    })
    if isinstance(value, dict) and "error" in value:
        result["available"] = False
    return result


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def insights(power, system):
    """Deterministic, inspectable rules. Missing evidence is never a PASS."""
    result = []
    def add(key, category, state, title, detail, action, evidence):
        result.append({"id": key, "category": category, "state": state, "title": title, "detail": detail,
                       "action": action, "evidence": evidence, "automatic_changes": False})
    state = power.get("status", {})
    battery, backend = state.get("battery", {}), state.get("backend", {})
    charge = number(battery.get("percent"))
    if not state:
        add("power-source", "Energia", "unknown", "Dati energetici non disponibili", "Verifica che Aether Power sia installato. Nessun consumo è stimato senza sensori.", "power", "aether-power doctor")
    elif backend.get("conflicts"):
        add("power-owner", "Energia", "attention", "Più gestori energetici rilevati", "Controlla i servizi prima di applicare un profilo. La diagnosi non ne disattiva nessuno.", "power", "TLP: servizi concorrenti rilevati")
    elif state.get("power_source") == "battery" and charge is not None and charge < 30:
        add("battery-low", "Energia", "attention", "Collega l'alimentatore prima di aggiornare", "La carica è inferiore al 30%. Per lavori lunghi puoi scegliere Efficienza dal pannello Energia.", "power", f"Carica misurata: {charge:g}%")
    elif state.get("power_source") == "battery" and state.get("profile") == "performance":
        add("battery-performance", "Energia", "attention", "Prestazioni attive a batteria", "Se non serve tutta la potenza, scegli Efficienza. Il profilo cambia soltanto su tua richiesta.", "power", "Sorgente: batteria · profilo: performance")
    else:
        observed = backend.get("available") is True and state.get("profile") in ("ultra", "efficiency", "balanced", "performance")
        add("power-policy", "Energia", "observed" if observed else "unknown", "Profilo energetico rilevato" if observed else "Profilo da verificare", "La lettura descrive il momento attuale; non garantisce ore di autonomia.", "power", "Profilo: " + str(state.get("profile") or "non disponibile"))
    pressure_some = ((state.get("pressure", {}).get("memory") or {}).get("some") or {})
    pressure = number(pressure_some.get("avg10_percent"))
    if pressure is not None and pressure > 10:
        add("memory-pressure", "Risorse", "attention", "La memoria sta rallentando il lavoro", "Apri Monitor attività e controlla le applicazioni in uso. Nessun processo viene chiuso dalla diagnosi.", "monitor", f"PSI memoria, attesa media ultimi 10 s: {pressure:g}%")
    storage = system.get("storage", {})
    available = number(storage.get("available_gib"))
    add("storage-space", "Archiviazione", "unknown" if available is None else "attention" if available < 2 else "observed",
        "Spazio da verificare" if available is None else "Spazio insufficiente per aggiornare" if available < 2 else "Spazio per la manutenzione rilevato",
        "Il controllo richiede almeno 2 GiB liberi nella partizione di sistema. La pulizia resta un'azione esplicita.", "storage", "Spazio disponibile: " + (f"{available:g} GiB" if available is not None else "non disponibile"))
    updates = system.get("updates", {})
    enrolled = updates.get("aether_release_repository")
    add("update-enrollment", "Aggiornamenti", "observed" if enrolled is True else "attention" if enrolled is False else "unknown",
        "Repository Aether registrato" if enrolled is True else "Repository Aether da verificare",
        "Questo controllo legge la configurazione locale. Non contatta il server e non dimostra che non esistano nuovi aggiornamenti.", "updates", "Registrazione del repository firmato: " + ("rilevata" if enrolled is True else "non rilevata" if enrolled is False else "sconosciuta"))
    if system.get("restart", {}).get("required") is True:
        add("restart-required", "Manutenzione", "attention", "Il sistema richiede un riavvio", "Salva i documenti e scegli tu quando riavviare. Aurora non avvia riavvii automatici.", "updates", "Indicatore locale /run/reboot-required")
    history = system.get("history", {}).get("items", [])
    if history and history[0].get("status") in ("failed", "running", "interrupted"):
        add("maintenance-history", "Manutenzione", "attention", "Controlla l'ultima operazione", "La cronologia registra un'operazione non conclusa con successo. Apri Ripristino per vedere lo stato reale.", "recovery", "Ultima operazione: " + str(history[0].get("status")))
    secure = system.get("security", {}).get("secure_boot")
    add("secure-boot", "Sicurezza", "observed" if secure is True else "attention" if secure is False else "unknown",
        "Secure Boot attivo" if secure is True else "Secure Boot non attivo" if secure is False else "Secure Boot non verificabile",
        "È lo stato letto dal firmware in questa sessione. Non certifica la catena di avvio di una futura installazione.", "security", "Variabile UEFI SecureBoot")
    add("data-protection", "Privacy", "unknown", "Cifratura e firewall richiedono verifica", "Non inferiamo LUKS o regole del firewall dal nome del sistema. Le note locali usano permessi privati, ma non sono un vault cifrato.", "security", "Nessuna verifica completa di LUKS o firewall eseguita")
    recovery = system.get("recovery", {})
    ready = recovery.get("available")
    add("package-recovery", "Ripristino", "observed" if ready is True else "unknown", "Ripristino pacchetti pronto" if ready is True else "Controlla la protezione del prossimo aggiornamento",
        "Il rollback protetto riguarda i sei componenti Aether. Snapshot e backup hanno scopi diversi; conserva una copia su un altro dispositivo.", "recovery", "Rollback pacchetti disponibile: " + ("sì" if ready is True else "non confermato"))
    hardware = power.get("hardware", {})
    unbound = [d for d in hardware.get("devices", []) if d.get("driver_bound") is False]
    if unbound:
        add("driver-binding", "Hardware", "attention", "Alcuni dispositivi non hanno un driver collegato", "Apri Gaming e hardware per leggere quali dispositivi sono coinvolti. Nessun driver viene installato automaticamente.", "gaming", f"Dispositivi PCI senza driver: {len(unbound)}")
    add("physical-validation", "Hardware", "unknown", "La compatibilità fisica va provata", "Sospensione, Wi-Fi, audio, schermi, controller e autonomia richiedono prove sul computer. Un rendering o una VM non bastano.", "gaming", "Prove fisiche: non eseguite da questo rapporto")
    order = {"attention": 0, "unknown": 1, "observed": 2}
    return sorted(result, key=lambda item: order[item["state"]])


def capabilities():
    return [{"id": key, "engine": name, "available": any(os.access(path, os.X_OK) and Path(path).is_file() for path in paths),
             "scope": "Executable availability only; hardware, pairing and game compatibility are not certified"}
            for key, name, paths in CAPABILITIES]


def report_for(power, maintenance, installed=None):
    power, maintenance = redact_power(power), redact_maintenance(maintenance)
    advice = insights(power, maintenance)
    return {
        "schema_version": 2, "aether_version": VERSION, "kind": "aurora-local-diagnostics",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "hardware": {**selected(power.get("hardware", {}), HARDWARE), "kernel": os.uname().release, "architecture": os.uname().machine},
        "power": power, "system": maintenance, "capabilities": installed if installed is not None else capabilities(),
        "insights": advice, "summary": {state: sum(item["state"] == state for item in advice) for state in ("attention", "observed", "unknown")},
        "intelligence": {"engine": "local-explainable-rules", "version": 1, "model_used": False,
                         "network_used": False, "automatic_changes": False, "background_service": False},
        "physical_validation": dict.fromkeys(("suspend_resume", "wifi_bluetooth", "video_decode", "audio", "trackpad",
                                             "external_displays", "battery_runtime", "installer_on_real_disk"), "not_run"),
        "privacy": "Selected hardware/model, capability and maintenance fields only. No account names, hostnames, file contents, storage paths, serials, MAC/IP addresses, SSIDs, private repository URLs or command logs. No automatic upload. Review before sharing.",
    }


def build_report():
    # Two fixed read-only local commands; neither refreshes repositories.
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        power = pool.submit(command, ["/usr/bin/aether-power", "doctor", "--json"])
        system = pool.submit(command, ["/usr/bin/aether-system", "status", "--json"])
        return report_for(power.result(), system.result())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local Aurora diagnostics and explainable suggestions; no network or automatic changes")
    parser.add_argument("--output", type=Path, help="New private report file, never overwritten")
    parser.add_argument("--benchmark", type=int, default=0, metavar="SECONDS", help="Optional 5–3600 second passive power measurement")
    args = parser.parse_args(argv)
    if args.benchmark and not 5 <= args.benchmark <= 3600:
        parser.error("--benchmark must be between 5 and 3600 seconds")
    report = build_report()
    if args.benchmark:
        report["benchmark"] = command(["/usr/bin/aether-power", "benchmark", "--duration", str(args.benchmark)], args.benchmark + 30)
    try:
        encoded = json.dumps(report, indent=2, allow_nan=False) + "\n"
        if args.output:
            if os.geteuid() == 0:
                raise PermissionError("Export reports as the normal user, without sudo or pkexec")
            descriptor = os.open(args.output.expanduser(), os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(encoded)
        print(encoded, end="")
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
