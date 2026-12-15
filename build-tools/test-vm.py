#!/usr/bin/env python3
"""Boot the actual ISO firmware path. No passthrough disks or host devices."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

from qmp import QMP


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def positive_int(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError('must be a positive integer') from None
    if number <= 0:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return number


def sha256sum(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--iso', type=Path)
    parser.add_argument('--boot-installed', action='store_true')
    parser.add_argument('--mode', choices=['bios', 'uefi'], default='bios')
    parser.add_argument('--tools', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=1200)
    parser.add_argument('--disk', type=Path)
    parser.add_argument('--share', type=Path,
                        help='Optional read-only QA share, visible as virtio-9p tag aether-qa')
    parser.add_argument('--cpus', type=positive_int, default=2,
                        help='number of virtual CPUs (default: 2)')
    parser.add_argument('--memory', type=positive_int, default=4096,
                        help='guest memory in MiB (default: 4096)')
    parser.add_argument('--live-entry', choices=['diagnostic', 'standard'],
                        default='diagnostic', help='GRUB live entry (default: diagnostic)')
    parser.add_argument('--media', choices=['cdrom', 'usb'], default='cdrom',
                        help='attach the live ISO as CD-ROM or read-only USB storage (default: cdrom)')
    parser.add_argument('--firmware-vars', type=Path, metavar='INPUT',
                        help='copy existing OVMF NVRAM for a UEFI boot')
    args = parser.parse_args(argv)
    if not args.boot_installed and not args.iso:
        parser.error('--iso is required for a live boot')
    if args.boot_installed and not args.disk:
        parser.error('--boot-installed requires a disposable --disk')
    if args.iso and not args.iso.is_file():
        parser.error('--iso must name an existing file')
    if args.share and (not args.share.is_dir() or args.share.is_symlink()):
        parser.error('--share must name a real existing directory')
    if args.firmware_vars:
        if args.mode != 'uefi':
            parser.error('--firmware-vars requires --mode uefi')
        if not args.firmware_vars.is_file():
            parser.error('--firmware-vars must name an existing file')
        destination = args.output/'OVMF_VARS.fd'
        if (args.firmware_vars.resolve() == destination.resolve()
                or (destination.exists() and args.firmware_vars.samefile(destination))):
            parser.error('--firmware-vars must differ from the output OVMF_VARS.fd')
    return args


def main(argv=None):
    args = parse_args(argv)
    iso_sha256 = sha256sum(args.iso) if args.iso else None
    args.output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    qemu = shutil.which('qemu-system-x86_64')
    firmware = Path('/usr/share/OVMF')
    options = []
    vga_device = 'virtio-vga,xres=1440,yres=900'
    if args.tools:
        tools = args.tools.resolve()
        qemu = str(tools/'usr/bin/qemu-system-x86_64')
        env['LD_LIBRARY_PATH'] = str(tools/'usr/lib/x86_64-linux-gnu')
        env['QEMU_MODULE_DIR'] = str(tools/'usr/lib/x86_64-linux-gnu/qemu')
        firmware = tools/'usr/share/OVMF'
        options += ['-L', str(tools/'usr/share/qemu')]
        vga_device += ',romfile=' + str(tools/'usr/share/seabios/vgabios-virtio.bin')
        if args.mode == 'bios':
            options += ['-bios', str(tools/'usr/share/seabios/bios-256k.bin')]
    if not qemu:
        raise SystemExit('qemu-system-x86_64 is required')
    qmp_port, serial_port = free_port(), free_port()
    variables_source = None
    if args.mode == 'uefi':
        variables = args.output/'OVMF_VARS.fd'
        variables_source = args.firmware_vars or firmware/'OVMF_VARS_4M.fd'
        shutil.copyfile(variables_source, variables)
        options += ['-drive', f'if=pflash,format=raw,readonly=on,file={firmware / "OVMF_CODE_4M.fd"}',
                    '-drive', f'if=pflash,format=raw,file={variables.resolve()}']
    if args.share:
        options += ['-fsdev', 'local,id=aether-qa,path=' + str(args.share.resolve()) + ',security_model=none,readonly=on',
                    '-device', 'virtio-9p-pci,fsdev=aether-qa,mount_tag=aether-qa']
    if args.disk:
        options += ['-drive', f'if=virtio,format=qcow2,file={args.disk.resolve()}']
    if args.iso:
        if args.media == 'usb':
            usb_device = 'usb-storage,drive=aether-live,removable=on'
            if not args.boot_installed:
                usb_device += ',bootindex=1'
            options += ['-drive', f'if=none,id=aether-live,format=raw,readonly=on,file={args.iso.resolve()}',
                        '-device', usb_device]
        else:
            options += ['-cdrom', str(args.iso.resolve())]
    cmd = [qemu, '-machine', 'q35', '-accel', 'tcg,thread=multi', '-cpu', 'max',
           '-smp', str(args.cpus), '-m', str(args.memory), '-display', 'none', '-vga', 'none',
           '-device', vga_device, '-device', 'qemu-xhci',
           '-device', 'usb-tablet', '-netdev', 'user,id=network0,restrict=on',
           '-device', 'virtio-net-pci,netdev=network0,romfile=',
           '-audiodev', 'none,id=audio0', '-device', 'intel-hda',
           '-device', 'hda-duplex,audiodev=audio0',
           '-qmp', f'tcp:127.0.0.1:{qmp_port},server=on,wait=off',
           '-serial', f'tcp:127.0.0.1:{serial_port},server=on,wait=off',
           '-boot', 'c' if args.boot_installed or args.media == 'usb' else 'd', '-no-reboot', *options]
    (args.output/'connection.json').write_text(json.dumps({
        'qmp_port': qmp_port, 'serial_port': serial_port, 'mode': args.mode,
        'iso': str(args.iso.resolve()) if args.iso else None,
        'iso_sha256': iso_sha256, 'boot_installed': args.boot_installed,
        'cpus': args.cpus, 'memory': args.memory, 'live_entry': args.live_entry,
        'media': args.media,
        'firmware_vars_source': str(variables_source.resolve()) if variables_source else None}, indent=2))
    commands = args.output/'serial-commands'
    commands.mkdir(exist_ok=True)
    qmp_commands = args.output/'qmp-commands'
    qmp_commands.mkdir(exist_ok=True)
    with (args.output/'qemu.log').open('wb') as stderr:
        process = None
        serial = None
        client = None
        failure = None
        termination_reason = 'launch_error'
        stage = 'launch'
        cleanup_errors = []
        cleanup_actions = []
        try:
            process = subprocess.Popen(cmd, stdout=stderr, stderr=stderr, env=env)
            termination_reason = 'startup_error'
            stage = 'serial_connection'
            for attempt in range(50):
                if process.poll() is not None:
                    raise SystemExit('QEMU stopped: ' + (args.output/'qemu.log').read_text())
                try:
                    serial = socket.create_connection(('127.0.0.1', serial_port), timeout=1)
                    break
                except OSError:
                    time.sleep(.2)
            if serial is None:
                raise SystemExit('QEMU serial endpoint did not start')
            serial.settimeout(.1)
            # Leave QMP free for interactive inspection while serial is logged.
            stage = 'qmp_initialization'
            client = QMP(qmp_port)
            client.close()
            client = None
            live_entry_selected = False
            collected = b''
            deadline = time.monotonic() + args.seconds
            stage = 'serial_logging'
            termination_reason = 'running'
            with (args.output/'serial.log').open('wb', buffering=0) as log:
                while time.monotonic() < deadline and process.poll() is None:
                    # The execution host isolates network namespaces per command.
                    # File queues keep QMP control inside the QEMU namespace.
                    for pending in sorted(qmp_commands.glob('*.json')):
                        if pending.name.endswith('.result.json'):
                            continue
                        result_path = pending.with_suffix('.result.json')
                        if result_path.exists():
                            continue
                        request = json.loads(pending.read_text())
                        operations = request if isinstance(request, list) else [request]
                        response = []
                        try:
                            control = QMP(qmp_port)
                            try:
                                for operation in operations:
                                    if operation.get('execute') == 'aether-qa-delay':
                                        delay = float(operation.get('arguments', {}).get('seconds', 0))
                                        if not 0 <= delay <= 2:
                                            raise ValueError('QA input delay must be between zero and two seconds')
                                        time.sleep(delay)
                                        response.append({'delay_seconds': delay})
                                    else:
                                        response.append(control.call(operation['execute'], operation.get('arguments')))
                            finally:
                                control.close()
                            result_path.write_text(json.dumps({'return': response}))
                        except Exception as error:
                            result_path.write_text(json.dumps({'error': str(error)}))
                    for pending in sorted(commands.glob('*.txt')):
                        serial.sendall(pending.read_bytes())
                        pending.rename(pending.with_suffix('.sent'))
                    if (args.output/'stop').exists():
                        termination_reason = 'stop_requested'
                        break
                    try:
                        block = serial.recv(65536)
                        if not block:
                            termination_reason = 'serial_eof'
                            break
                    except socket.timeout:
                        block = b''
                    log.write(block)
                    collected = (collected + block)[-150000:]
                    if not args.boot_installed and not live_entry_selected and b'Diagnostica' in collected:
                        # Select an explicit hotkey only after the real GRUB menu appears.
                        serial.sendall(b'd' if args.live_entry == 'diagnostic' else b'p')
                        live_entry_selected = True
                        print(f'Selected {args.live_entry} entry through the real GRUB menu.', flush=True)
                    if b'AETHER_SMOKE ' in block:
                        print('Guest diagnostics reached. VM remains open for inspection.', flush=True)
            if termination_reason == 'running':
                termination_reason = 'qemu_exit' if process.poll() is not None else 'timeout'
            if process.poll() is None:
                stage = 'final_qmp'
                try:
                    client = QMP(qmp_port)
                    client.call('screendump', {'filename': str((args.output/'last-frame.ppm').resolve())})
                    try:
                        client.call('quit')
                    except (ConnectionResetError, BrokenPipeError, json.JSONDecodeError):
                        # QEMU may close QMP immediately after acknowledging shutdown.
                        pass
                    client.close()
                    client = None
                except (OSError, json.JSONDecodeError):
                    # Guest poweroff can close QMP between poll() and connect().
                    # Accept only an observed clean process exit; keep live QMP
                    # failures and nonzero exits visible to the test harness.
                    try:
                        clean_exit = process.wait(timeout=2) == 0
                    except subprocess.TimeoutExpired:
                        clean_exit = False
                    if not clean_exit:
                        raise
                    termination_reason = 'qemu_exit'
            stage = 'wait_exit'
            returncode = process.wait(timeout=20)
            if returncode != 0:
                raise SystemExit('QEMU exited with code ' + str(returncode))
        except BaseException as error:
            failure = {'type': type(error).__name__, 'message': str(error), 'stage': stage}
            if termination_reason == 'running':
                termination_reason = 'error'
            raise
        finally:
            # Cleanup must not hide an EOF/QMP/guest error. Always record the
            # actual process status, including negative signal return codes.
            for name, endpoint in [('qmp', client), ('serial', serial)]:
                if endpoint is not None:
                    try:
                        endpoint.close()
                    except Exception as error:
                        cleanup_errors.append({'stage': name + '_close', 'message': str(error)})
            if process is not None and process.poll() is None:
                shutdown = None
                try:
                    shutdown = QMP(qmp_port)
                    shutdown.call('quit')
                    cleanup_actions.append('qmp_quit')
                except Exception as error:
                    cleanup_errors.append({'stage': 'qmp_quit', 'message': str(error)})
                finally:
                    if shutdown is not None:
                        try:
                            shutdown.close()
                        except Exception as error:
                            cleanup_errors.append({'stage': 'qmp_close', 'message': str(error)})
                for action in ['wait', 'terminate', 'kill']:
                    try:
                        if action != 'wait' and process.poll() is None:
                            getattr(process, action)()
                            cleanup_actions.append(action)
                        process.wait(timeout=5)
                        break
                    except subprocess.TimeoutExpired:
                        continue
                    except Exception as error:
                        cleanup_errors.append({'stage': action, 'message': str(error)})
            returncode = process.poll() if process is not None else None
            result = {
                'qemu_exit_code': returncode,
                'termination_reason': termination_reason,
                'termination_signal': -returncode if returncode is not None and returncode < 0 else None,
                'error': failure,
                'cleanup_actions': cleanup_actions,
                'cleanup_errors': cleanup_errors,
            }
            try:
                (args.output/'exit.json').write_text(json.dumps(result, indent=2) + '\n')
            except OSError as error:
                if failure is None:
                    raise
                print('Could not write exit.json: ' + str(error), file=sys.stderr)


if __name__ == '__main__':
    main()
