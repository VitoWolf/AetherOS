#!/usr/bin/env python3
"""Small QEMU QMP client; local TCP only, for the isolated build VM."""
import argparse
import json
import socket
import sys


class QMP:
    def __init__(self, port):
        self.socket = socket.create_connection(('127.0.0.1', port), timeout=15)
        self.file = self.socket.makefile('rwb', buffering=0)
        self.greeting = json.loads(self.file.readline())
        self.call('qmp_capabilities')

    def call(self, operation, arguments=None):
        payload = {'execute': operation}
        if arguments is not None:
            payload['arguments'] = arguments
        self.file.write(json.dumps(payload).encode() + b'\n')
        while True:
            result = json.loads(self.file.readline())
            if 'return' in result:
                return result['return']
            if 'error' in result:
                raise RuntimeError(result['error'])

    def close(self):
        self.file.close()
        self.socket.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('port', type=int)
    parser.add_argument('operation')
    parser.add_argument('arguments', nargs='?', default='{}')
    args = parser.parse_args()
    client = QMP(args.port)
    try:
        print(json.dumps(client.call(args.operation, json.loads(args.arguments))))
    finally:
        client.close()


if __name__ == '__main__':
    main()
