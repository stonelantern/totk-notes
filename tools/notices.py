"""The third-party notices of the shared build, made from what it actually ships (build.py calls `write`).

PyInstaller's own record of the build (Analysis-00.toc) lists every module and library that went into the program; each
module is traced to the package it came from (importlib.metadata), and each package's licence files are copied in
whole. A package that ships with no description in PURPOSE, or with no licence text, stops the build: the notices
cannot quietly fall behind what ships, as the hand-written list did (it missed fontTools, OpenSSL, libffi, the
WebView2 DLLs and five Python packages: audit 2026-11-17, A9 and A10).

  python tools/notices.py <Analysis-00.toc> <out file>     writes the notices on their own (a check)
"""
import ast
import importlib.metadata as md
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

# What each shipped package does here; a package not named here stops the build until it is described (or excluded).
PURPOSE = {
    'numpy': 'images, the dragons\' models and memory searches',
    'backports.zstd': 'reading the game\'s compressed files',
    'fonttools': 'making the game\'s fonts ready for the page at the first run',
    'pywebview': 'the app\'s window, on Windows\' WebView2',
    'pythonnet': 'pywebview\'s bridge to Windows (.NET)',
    'clr_loader': 'loads .NET for pythonnet',
    'cffi': 'used by clr_loader',
    'pycparser': 'used by cffi',
    'bottle': 'used by pywebview',
    'proxy_tools': 'used by pywebview',
    'typing_extensions': 'used by pywebview',
    'winrt-runtime': 'the bridge to Windows\' own text recognition (the words in a player\'s recording of voice memories)',
    'winrt-Windows.Media.Ocr': 'Windows\' text recognition, through winrt-runtime',
    'winrt-Windows.Globalization': 'the languages it reads',
    'winrt-Windows.Graphics.Imaging': 'the pictures it reads',
    'winrt-Windows.Storage.Streams': 'used for those pictures',
    'winrt-Windows.Foundation': 'used by the other winrt packages',
    'winrt-Windows.Foundation.Collections': 'used by the other winrt packages',
}

# A licence text for a package whose wheel carries none (its metadata names the licence; the text is that licence's
# standard one with the author's name, as the package's own repository has it).
MIT = '''MIT License

Copyright (c) {who}

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''
NO_FILE = {'proxy_tools': MIT.format(who='Jonathan Tushman')}
MEDIABUNNY = '1.66.8'       # the version of app/web/mediabunny.min.mjs (spike/test_voicemedia.js knows it by its sha256)

# Microsoft's WebView2 SDK, whose DLLs pywebview ships (Microsoft.Web.WebView2.Core/WinForms, WebView2Loader,
# WebBrowserInterop): the licence of the Microsoft.Web.WebView2 NuGet package, word for word (nuget.org, the licence
# page of 1.0.3856.49, the version pywebview 6.2.1 ships, read 2026-11-23; 1.0.2903.40's is the same text).
WEBVIEW2_VERSION = '1.0.3856.49'
WEBVIEW2 = '''Copyright (C) Microsoft Corporation. All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

   * Redistributions of source code must retain the above copyright notice, this list of conditions and the following
disclaimer.
   * Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the
following disclaimer in the documentation and/or other materials provided with the distribution.
   * The name of Microsoft Corporation, or the names of its contributors may not be used to endorse or promote products
derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
'''


def shipped(toc_path):
    """(top-level module names, library file names) in the build, from PyInstaller's Analysis-00.toc."""
    data = ast.literal_eval(open(toc_path, encoding='utf-8').read())
    mods, libs = set(), set()

    def walk(x):
        if isinstance(x, (list, tuple)):
            if len(x) == 3 and all(isinstance(v, str) for v in x) and x[2] in ('PYMODULE', 'EXTENSION', 'BINARY'):
                (libs if x[2] == 'BINARY' else mods).add(os.path.basename(x[0]) if x[2] == 'BINARY' else x[0].split('.')[0])
            else:
                for y in x:
                    walk(y)
    walk(data)
    return mods, libs


def _licences(dist):
    files = [f for f in (dist.files or []) if any(w in str(f).lower() for w in ('license', 'licence', 'copying'))
             and not str(f).endswith(('.py', '.pyc'))]
    texts = []
    for f in files:
        try:
            with open(f.locate(), encoding='utf-8', errors='replace') as fh:
                texts.append((str(f).replace('\\', '/').split('/')[-1], fh.read()))
        except OSError:
            pass
    return texts


def _read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def notices(toc_path, mc_source=None):
    """The notices' text. ValueError naming what is missing when a shipped package has no description or licence."""
    mods, libs = shipped(toc_path)
    owner = md.packages_distributions()
    dists = sorted({d for m in mods for d in owner.get(m, ())}, key=str.lower)
    missing = [d for d in dists if d not in PURPOSE]
    if missing:
        raise ValueError(f'shipped but not described in tools/notices.py PURPOSE (describe or exclude them): {missing}')
    rows, sections = [], []
    for name in dists:
        d = md.distribution(name)
        lic = d.metadata.get('License-Expression') or (d.metadata.get('License') or '').split('\n')[0][:60] or 'see below'
        texts = _licences(d) or ([('LICENSE', NO_FILE[name])] if name in NO_FILE else [])
        if not texts:
            raise ValueError(f'{name} {d.version} ships with no licence text: add it to NO_FILE in tools/notices.py')
        rows.append((f'{name} {d.version}', PURPOSE[name], lic))
        sections += [(f'{name} {d.version}: {fname}', text) for fname, text in texts]
    # What is not a Python package: Python itself (its licence covers the libraries of its Windows build that ship
    # with it: OpenSSL, libffi, bzip2, xz, zlib, expat, mpdecimal, and Microsoft's C runtime), PyInstaller's
    # bootloader, Microsoft's WebView2 SDK, the page's three scripts of others, and mc_decode.
    py = f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}'
    rows.insert(0, (f'Python {py}', 'runs the program (with its OpenSSL, libffi, bzip2, xz, zlib, expat, mpdecimal '
                                     'and the Microsoft C runtime)', 'PSF-2.0 and the licences in its text'))
    sections.insert(0, (f'Python {py}: LICENSE.txt', _read(os.path.join(sys.base_prefix, 'LICENSE.txt'))))
    pi = md.distribution('pyinstaller')
    rows.append((f'PyInstaller bootloader {pi.version}', 'starts the packaged program',
                 'GPL-2.0-or-later with the bootloader exception (it may be used with programs of any licence)'))
    sections += [(f'PyInstaller {pi.version}: {n}', t) for n, t in _licences(pi)]
    if any(lib.startswith(('Microsoft.Web.WebView2', 'WebView2Loader', 'WebBrowserInterop')) for lib in libs) or 'webview' in mods:
        rows.append((f'Microsoft WebView2 SDK {WEBVIEW2_VERSION}', 'pywebview\'s link to Windows\' WebView2',
                     'Microsoft\'s BSD-style licence (below)'))
        sections.append(('Microsoft WebView2 SDK: LICENSE', WEBVIEW2))
    # (the first two scripts carry no version number of their own: none is claimed)
    rows.append(('QR Code Generator for JavaScript (Kazuhiko Arase)', 'draws a build\'s QR picture',
                 'MIT (its notice is in web/qrcode.js)'))
    rows.append(('jsQR (Cosmo Wolfe)', 'reads a build from a QR picture', 'Apache-2.0'))
    sections.append(('jsQR: LICENSE', _read(os.path.join(ROOT, 'app', 'web', 'jsQR-LICENSE.txt'))))
    # (MPL-2.0 asks that whoever gets it is told where its source is; the file is the package's own, unchanged)
    rows.append((f'Mediabunny {MEDIABUNNY} (Vanilagy and contributors)', 'takes the sound and the pictures out of a player\'s own video (web/mediabunny.min.mjs, unchanged)',
                 'MPL-2.0; its source: https://github.com/Vanilagy/mediabunny, and in the package '
                 f'https://registry.npmjs.org/mediabunny/-/mediabunny-{MEDIABUNNY}.tgz'))
    sections.append((f'Mediabunny {MEDIABUNNY}: LICENSE', _read(os.path.join(ROOT, 'app', 'web', 'mediabunny-LICENSE.txt'))))
    if mc_source:
        rows.append(('mc_decode: MeshCodec (dt-12345) with zstd', 'unpacks the dragons\' models',
                     'GPL-2.0 (a separate program; its complete source is in mc_decode-source); zstd BSD-3-Clause'))
        sections.append(('MeshCodec: LICENSE', _read(os.path.join(mc_source, 'LICENSE'))))
        sections.append(('zstd (in mc_decode): LICENSE', _read(os.path.join(mc_source, 'lib', 'zstd', 'LICENSE'))))
    out = ['Third-party software in TotK Notes', '=' * 34, '',
           "TotK Notes' own code is under the MIT licence (LICENSE). The program ships with these, each under its own",
           'licence, whose full text follows the list. Windows\' WebView2 Runtime itself is part of Windows and is not shipped.',
           '']
    w = max(len(r[0]) for r in rows)
    out += [f'{n.ljust(w)}  {p}\n{"".ljust(w)}  licence: {lic}' for n, p, lic in rows]
    for title, text in sections:
        out += ['', '', '-' * 100, title, '-' * 100, '', text.strip()]
    return '\n'.join(out) + '\n'


def write(toc_path, path, mc_source=None):
    text = notices(toc_path, mc_source)
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text)
    return text


if __name__ == '__main__':
    print(f'{len(write(sys.argv[1], sys.argv[2])) // 1024} KB written')
