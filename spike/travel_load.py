"""Gate 5, measured again where the feature actually runs: the canary inside a real server process, with the live
sampler and a page's stream going at the same time.

The first measurement (spike/travel_probe.py) was made in a process of its own, which is not where the app will do
this. In the server the sampler, the stream and the request threads share one GIL -- Python switches between threads
about every 5 ms -- and the garbage collector can stop them all for tens of milliseconds. The disarm has to land
inside one frame, so a measurement without that load is not a measurement of the thing being shipped.

This starts the app's own server on a port of its own with its own settings (server.scratch, as CLAUDE.md requires),
keeps a thread asking it for live readings so the sampler really runs, and then arms and disarms the canary in that
same process, as many times as asked. It writes into the game exactly as the canary does and puts everything back.

  travel_load.py [N] [--priority on|off]   N arms (40 by default) under the server's load, with the arming
                         thread lifted (on, as shipped) or not, to measure what the lift buys
"""
import os
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft           # noqa: E402
import server                     # noqa: E402
import travel_probe as probe      # noqa: E402

PORT = 8802


def poll(url, stop):
    """A page asking for live readings, which is what makes the server read the game at its own rate."""
    while not stop.is_set():
        try:
            urllib.request.urlopen(url, timeout=5).read()
        except OSError:
            time.sleep(0.05)


def main(runs=40):
    folder = os.path.join(os.environ.get('TEMP', '.'), 'totknotes-travel-load')
    server.scratch(folder)
    server.init_data()
    port = server.serve(PORT)
    key = server.KEY if hasattr(server, 'KEY') else None
    base = 'http://127.0.0.1:%d' % port
    print('server on %s (its settings in %s)' % (base, folder))
    stop = threading.Event()
    req = urllib.request.Request(base + '/api/live', headers={'X-TotK-Key': key} if key else {})
    threads = [threading.Thread(target=poll, args=(req, stop), daemon=True) for _ in range(3)]
    for th in threads:
        th.start()
    time.sleep(3.0)      # let the sampler attach and get going before anything is measured
    try:
        probe.run(runs)
        print('the arming thread was %s' % ('lifted to THREAD_PRIORITY_HIGHEST' if ft.raised else 'at normal priority'))
    finally:
        stop.set()
        for th in threads:
            th.join(timeout=2)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--priority' in args:
        k = args.index('--priority')
        ft.RAISE = args[k + 1] == 'on'
        del args[k:k + 2]
    main(int(args[0]) if args else 40)
