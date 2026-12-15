#!/usr/bin/env python3
"""Queue local QMP operations for test-vm.py's isolated network namespace."""
import argparse
import json
from pathlib import Path
import sys
import time
import uuid


def execute(output, operations, timeout=30):
    directory = Path(output)/'qmp-commands'
    directory.mkdir(exist_ok=True)
    request = directory/(str(time.time_ns())+'-'+uuid.uuid4().hex+'.json')
    temporary = request.with_suffix('.tmp')
    temporary.write_text(json.dumps(operations))
    temporary.rename(request)
    response = request.with_suffix('.result.json')
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if response.exists():
            value = json.loads(response.read_text())
            if 'error' in value:
                raise RuntimeError(value['error'])
            return value['return']
        time.sleep(.15)
    raise TimeoutError('VM control queue did not answer: '+str(request))


def key_event(qcode, down):
    return {'type':'key','data':{'down':down,'key':{'type':'qcode','data':qcode}}}


def type_text(text):
    operations=[]
    simple={' ':'spc','\n':'ret','\t':'tab','-':'minus','.':'dot','/':'slash',',':'comma'}
    for char in text:
        code=char.lower() if char.isascii() and char.isalnum() else simple.get(char)
        if not code:
            raise ValueError('Unsupported keyboard character: '+repr(char))
        events=[]
        if char.isupper(): events.append(key_event('shift',True))
        events.extend([key_event(code,True),key_event(code,False)])
        if char.isupper(): events.append(key_event('shift',False))
        operations.append({'execute':'input-send-event','arguments':{'events':events}})
    return operations


def click(x,y,width=1440,height=900):
    # Separate pointer motion, press and release across USB polling intervals.
    # Execute the short delays inside the VM host queue, independent of serial I/O.
    motion=[{'type':'abs','data':{'axis':'x','value':round(x/(width-1)*32767)}},
            {'type':'abs','data':{'axis':'y','value':round(y/(height-1)*32767)}}]
    return [
        {'execute':'input-send-event','arguments':{'events':motion}},
        {'execute':'aether-qa-delay','arguments':{'seconds':.12}},
        {'execute':'input-send-event','arguments':{'events':[{'type':'btn','data':{'down':True,'button':'left'}}]}},
        {'execute':'aether-qa-delay','arguments':{'seconds':.12}},
        {'execute':'input-send-event','arguments':{'events':[{'type':'btn','data':{'down':False,'button':'left'}}]}}
    ]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('operation')
    parser.add_argument('arguments',nargs='?',default='{}')
    args=parser.parse_args()
    if args.operation=='screenshot':
        from PIL import Image
        destination=Path(args.arguments).resolve()
        ppm=destination.with_suffix('.ppm')
        execute(args.output,{'execute':'screendump','arguments':{'filename':str(ppm)}})
        Image.open(ppm).save(destination)
        print(str(destination))
        return
    if args.operation=='hotkey':
        codes=args.arguments.split('+')
        events=[key_event(code,True) for code in codes]+[key_event(code,False) for code in reversed(codes)]
        operations={'execute':'input-send-event','arguments':{'events':events}}
    elif args.operation=='text':
        operations=type_text(args.arguments)
    elif args.operation=='click':
        operations=click(**json.loads(args.arguments))
        result=execute(args.output,operations)
        print(json.dumps(result))
        return
    else:
        operations={'execute':args.operation,'arguments':json.loads(args.arguments)}
    print(json.dumps(execute(args.output,operations)))


if __name__=='__main__':
    main()
