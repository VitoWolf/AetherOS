#!/usr/bin/python3 -I
"""Install the exact local Aether bundle through APT, preserving its trust config."""
import contextlib
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import tempfile

VERSION = '1.0.0~rc4+aurora.1'
PACKAGES = {'aether-runtime', 'aether-release', 'aether-power', 'aether-desktop', 'aether-control', 'aether-update'}
REQUIRED_PREVIOUS = {'aether-power', 'aether-desktop', 'aether-control'}
ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
       'DEBIAN_FRONTEND': 'noninteractive', 'NEEDRESTART_MODE': 'l'}
APT = ['/usr/bin/apt-get', '-o', 'APT::Get::AllowUnauthenticated=false',
       '-o', 'Acquire::AllowInsecureRepositories=false',
       '-o', 'Acquire::AllowDowngradeToInsecureRepositories=false', '-o', 'Dpkg::Options::=--force-confold']
LOCK_DIRECTORY = Path('/run/aether-system')
STAGING_PARENT = Path('/var/cache/aether-update')


def terminate_child(process):
    if process.poll() is not None:
        return
    for sig, timeout in ((signal.SIGINT, 20), (signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, sig)
        try:
            process.wait(timeout=timeout)
            return
        except subprocess.TimeoutExpired:
            pass


def run(args, capture=False, timeout=30):
    process = subprocess.Popen(args, env=ENV, text=True, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE if capture else None,
                               stderr=subprocess.PIPE if capture else None, start_new_session=True)
    try:
        output, error = process.communicate(timeout=timeout)
    except BaseException:
        terminate_child(process)
        raise
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, args, output=output, stderr=error)
    return subprocess.CompletedProcess(args, process.returncode, output, error)


def checked_directory(path):
    if not path.is_absolute():
        raise ValueError('Serve una directory di sistema assoluta.')
    current = Path('/')
    for part in path.parts[1:]:
        current /= part
        if not current.exists() and not current.is_symlink():
            current.mkdir(mode=0o755)
        info = current.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError('Directory di sistema non sicura: ' + str(current))


@contextlib.contextmanager
def maintenance_lock():
    checked_directory(LOCK_DIRECTORY)
    descriptor = os.open(LOCK_DIRECTORY / 'maintenance.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('È già in corso una manutenzione Aether. Attendi che finisca.') from error
        yield
    finally:
        os.close(descriptor)


@contextlib.contextmanager
def update_inhibitor():
    if not Path('/run/systemd/system').is_dir():
        yield
        return
    process = subprocess.Popen([
        '/usr/bin/systemd-inhibit', '--what=idle:sleep:shutdown', '--mode=block', '--who=Aether Update',
        '--why=Installazione del bundle Aether RC4 in corso', '/usr/bin/python3', '-I', '-c',
        "import sys; sys.stdout.write('ready\\n'); sys.stdout.flush(); sys.stdin.buffer.read()"],
        env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            if not selector.select(timeout=5) or os.read(process.stdout.fileno(), 16) != b'ready\n':
                raise ValueError('Impossibile proteggere l’aggiornamento dalla sospensione: verifica systemd-logind.')
        yield
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            terminate_child(process)
        process.stdout.close()


def read_checksums(directory):
    path = directory / 'SHA256SUMS'
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError('Manifesto checksum mancante o non valido.')
    expected = {}
    for line in path.read_text().splitlines():
        digest, filename = line.split(maxsplit=1)
        filename = filename.removeprefix('*').removeprefix('./')
        if (not re.fullmatch(r'[A-Fa-f0-9]{64}', digest) or
                not re.fullmatch(r'[A-Za-z0-9._+~:-]+\.deb', filename) or
                Path(filename).name != filename or filename in expected):
            raise ValueError('Manifesto checksum non valido.')
        expected[filename] = digest.lower()
    return expected


def file_hash(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError('Il pacchetto non è un file regolare: ' + path.name)
        digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
        return digest.hexdigest()


def verify_packages(directory, expected=None):
    expected = read_checksums(directory) if expected is None else expected
    files = sorted(directory.glob('*.deb'))
    if len(files) != len(PACKAGES) or {p.name for p in files} != set(expected):
        raise ValueError('Servono tutti e sei i pacchetti originali del bundle.')
    found = set()
    for path in files:
        if file_hash(path) != expected[path.name]:
            raise ValueError('Verifica SHA-256 fallita: ' + path.name)
        fields = run(['/usr/bin/dpkg-deb', '-W', '--showformat=${Package}\t${Version}\t${Architecture}', str(path)], True).stdout.split('\t')
        if len(fields) != 3:
            raise ValueError('Metadati del pacchetto non validi: ' + path.name)
        name, version, arch = fields
        if name not in PACKAGES or name in found or version != VERSION or arch != ('amd64' if name == 'aether-control' else 'all'):
            raise ValueError('Identità del pacchetto non valida: ' + path.name)
        found.add(name)
    return files


@contextlib.contextmanager
def staged_packages(files, expected):
    """APT reads a root-owned verified copy, never mutable files in Downloads."""
    checked_directory(STAGING_PARENT)
    with tempfile.TemporaryDirectory(prefix='bundle-', dir=STAGING_PARENT) as temporary:
        destination = Path(temporary)
        for original in files:
            descriptor = os.open(original, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, 'rb') as source:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    raise ValueError('Il pacchetto non è un file regolare.')
                with (destination / original.name).open('xb') as target:
                    for chunk in iter(lambda: source.read(1024 * 1024), b''):
                        target.write(chunk)
                    target.flush()
                    os.fsync(target.fileno())
                (destination / original.name).chmod(0o644)
        copied = verify_packages(destination, expected)
        destination.chmod(0o755)  # Let APT's _apt sandbox read the verified archives.
        yield copied


def check_battery(power):
    battery = power.get('battery', {})
    if not isinstance(battery, dict) or not battery.get('present') or power.get('power_source') == 'ac':
        return
    percent = battery.get('percent')
    if not isinstance(percent, (int, float)) or isinstance(percent, bool) or not math.isfinite(percent) or not 0 <= percent <= 100:
        raise ValueError('Carica della batteria non rilevabile: collega l’alimentatore prima di aggiornare.')
    if percent < 30:
        raise ValueError('Batteria sotto il 30%: collega l’alimentatore prima di aggiornare.')


def installed_version(name):
    try:
        value = run(['/usr/bin/dpkg-query', '-W', '-f=${db:Status-Status}\t${Version}', name], True).stdout
    except subprocess.CalledProcessError as error:
        if error.returncode == 1:
            return None
        raise
    status, _, version = value.partition('\t')
    return version if status == 'installed' and version else None


def check_downgrades():
    for name in sorted(PACKAGES):
        version = installed_version(name)
        if version is None:
            if name in REQUIRED_PREVIOUS:
                raise ValueError('L’installazione Aether precedente non è completa: ' + name)
            continue
        try:
            run(['/usr/bin/dpkg', '--compare-versions', version, 'gt', VERSION], True)
        except subprocess.CalledProcessError as error:
            if error.returncode == 1:
                continue
            raise
        raise ValueError('Il componente ' + name + ' è più recente del bundle: downgrade rifiutato.')


def preflight():
    check_downgrades()
    available = os.statvfs('/')
    if available.f_bavail * available.f_frsize < 2 * 1024**3:
        raise ValueError('Libera almeno 2 GiB sul disco di sistema prima di aggiornare.')
    if run(['/usr/bin/dpkg', '--audit'], True).stdout.strip():
        raise ValueError('DPKG segnala pacchetti incompleti: risolvere prima di aggiornare.')
    # RC1 already exposes these keys; no new preflight CLI is required.
    power = json.loads(run(['/usr/bin/aether-power', 'status', '--json'], True).stdout)
    if not isinstance(power, dict):
        raise ValueError('Stato del gestore energetico non valido.')
    check_battery(power)
    status = json.loads(run(['/usr/bin/aether-system', 'status'], True).stdout)
    if not isinstance(status, dict) or status.get('storage', {}).get('is_live'):
        raise ValueError('Avvia Aether dal disco installato prima di aggiornare.')
    readiness = status.get('preflight')
    if isinstance(readiness, dict) and readiness.get('allowed') is not True:
        raise ValueError('Preflight: ' + '; '.join(map(str, readiness.get('blockers', []))))
    return status


def verify_installed():
    mismatches = [name for name in sorted(PACKAGES) if installed_version(name) != VERSION]
    if mismatches:
        raise ValueError('Versione installata non confermata: ' + ', '.join(mismatches))
    if run(['/usr/bin/dpkg', '--audit'], True).stdout.strip():
        raise ValueError('DPKG segnala una configurazione incompleta dopo l’aggiornamento.')


def main():
    if sys.argv[1:] not in ([], ['--check']):
        raise ValueError('Uso: sudo python3 install-upgrade.py [--check]')
    directory = Path(__file__).resolve().parent / 'packages'
    expected = read_checksums(directory)
    files = verify_packages(directory, expected)
    if sys.argv[1:] == ['--check']:
        print('SHA-256 e identità dei sei pacchetti: OK. Nessuna modifica eseguita.')
        return
    if os.geteuid() != 0:
        raise ValueError('Avvia con sudo python3 install-upgrade.py per installare.')
    if run(['/usr/bin/dpkg', '--print-architecture'], True).stdout.strip() != 'amd64':
        raise ValueError('Il bundle è per Aether OS amd64.')
    if 'boot=live' in Path('/proc/cmdline').read_text().split() or Path('/run/live/medium').exists():
        raise ValueError('Avvia Aether dal disco installato prima di aggiornare.')
    status = preflight()
    print('Verifica completata. Aggiornamento di Aether RC4 in corso.', flush=True)
    with update_inhibitor():
        # Older aether-system helpers take this same lock internally. Invoke the
        # snapshot before our long operation owns it, avoiding a recursive lock.
        if status.get('snapshots', {}).get('supported'):
            run(['/usr/bin/aether-system', 'snapshot'], timeout=180)
        with maintenance_lock(), staged_packages(files, expected) as local_files:
            preflight()  # Recheck after acquiring the lock and copying the bundle.
            run(APT + ['update', '--error-on=any'], timeout=7200)
            check_battery(json.loads(run(['/usr/bin/aether-power', 'status', '--json'], True).stdout))
            run(APT + ['--assume-yes', '--no-remove', 'install'] + [str(p) for p in local_files], timeout=7200)
            verify_installed()
    print('\nAether OS 1.0.0-rc.4+aurora.1 installato e versioni dei sei componenti verificate. '
          'Salva il lavoro e riavvia dal menu di sistema.\n'
          'La migrazione del desktop verrà applicata al prossimo accesso; il profilo energetico è conservato.\n'
          'Il riavvio non è automatico.', flush=True)


if __name__ == '__main__':
    def interrupted(signum, frame):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print('Aggiornamento interrotto: ' + str(error), file=sys.stderr)
        print('Se APT era già iniziato, controlla dpkg --audit e l’output precedente prima di riavviare.', file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('Aggiornamento interrotto. Verifica dpkg --audit prima di riavviare o riprovare.', file=sys.stderr)
        sys.exit(130)
