"""Operate a traveling printing museum kit from the terminal."""
import argparse
import json
from pathlib import Path
import sys

from .ledger import Shelves
from .terminal import ACTIONS, act, listen, parse, shuffle_intake, time_fit, tour


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--archive', default='var/field.sqlite')
    commands = cli.add_subparsers(dest='operation', required=True)
    for name in ACTIONS:
        sub = commands.add_parser(name)
        sub.add_argument('--input', type=Path)
    commands.add_parser('demo')
    metric = commands.add_parser('bench')
    metric.add_argument('--rows', type=int, default=251)
    metric.add_argument('--repeat', type=int, default=4)
    replay = commands.add_parser('fuzz')
    replay.add_argument('--rounds', type=int, default=32)
    replay.add_argument('--seed', type=int, default=1585)
    service = commands.add_parser('serve')
    service.add_argument('--host', default='127.0.0.1')
    service.add_argument('--port', type=int, default=22380)
    args = cli.parse_args(argv)
    shelf = Shelves(args.archive)
    try:
        if args.operation == 'serve':
            with listen(args.host, args.port, shelf) as desk:
                try:
                    desk.serve_forever(poll_interval=.1)
                except KeyboardInterrupt:
                    return
            return
        if args.operation == 'demo':
            answer = tour(shelf)
        elif args.operation == 'bench':
            answer = time_fit(shelf, args.rows, args.repeat)
        elif args.operation == 'fuzz':
            answer = shuffle_intake(shelf, args.rounds, args.seed)
        else:
            raw = args.input.read_text(encoding='utf-8') if args.input else sys.stdin.read()
            answer = act(shelf, args.operation, parse(raw))
        print(json.dumps(answer, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError) as failure:
        cli.exit(2, f'formcase: {failure}\n')


if __name__ == '__main__':
    main()
