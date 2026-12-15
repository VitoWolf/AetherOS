#!/usr/bin/env python3
"""Send commands to the disposable VM's serial console through a file queue."""
import argparse
import base64
from pathlib import Path
import time
import uuid


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('command_file',type=Path)
    p.add_argument('--login',action='store_true')
    p.add_argument('--username',default='aether')
    p.add_argument('--password',default='live')
    p.add_argument('--passwordless',action='store_true',
                   help='Live RC5 console login: do not wait for a password prompt')
    args=p.parse_args()
    log=args.output/'serial.log'
    queue=args.output/'serial-commands'
    queue.mkdir(exist_ok=True)
    def read(): return log.read_text(errors='replace') if log.exists() else ''
    def send(value):
        target=queue/(str(time.time_ns())+'-'+uuid.uuid4().hex+'.txt')
        temporary=target.with_suffix('.tmp')
        temporary.write_text(value)
        temporary.rename(target)
    def wait(pattern,offset=0,seconds=240):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            if pattern in read()[offset:]: return
            time.sleep(.5)
        raise TimeoutError('Guest did not reach expected console state: '+pattern)
    if args.login:
        wait('login: ')
        offset=len(read()); send(args.username+'\n')
        if not args.passwordless:
            wait('Password:',offset)
            offset=len(read()); send(args.password+'\n')
        wait(args.username+'@',offset)
    script='export SYSTEMD_PAGER=cat PAGER=cat\n'+args.command_file.read_text()
    encoded=base64.b64encode(script.encode()).decode()
    command="printf '%s' '"+encoded+"' | base64 -d | bash\n"
    if len(command)>3900:
        raise ValueError('Split the guest command file: serial canonical lines are limited to 4096 bytes')
    send(command)
    print('Serial commands queued for disposable VM.',flush=True)


if __name__=='__main__': main()
