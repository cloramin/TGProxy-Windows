# Third-party software

The project code is MIT-licensed. Its dependencies retain their own licenses.

| Component | License / notice | Use |
| --- | --- | --- |
| [ZXing-C++](https://github.com/zxing-cpp/zxing-cpp) | [Apache 2.0](third_party/zxing-LICENSE.txt) | QR encoding and decoding |
| [MTProxy Checker](https://github.com/alimghmi/mtproxychecker) | MIT; [full notice](third_party/mtproxy-checker-LICENSE.txt) | Obfuscated2, FakeTLS and MTProto request/response checking |
| [Qt / PySide6](https://doc.qt.io/qtforpython-6/licenses.html) | Qt LGPLv3/GPLv3/commercial terms, as applicable; see bundled notices | Desktop interface |
| [cryptography](https://github.com/pyca/cryptography) | Apache-2.0 or BSD-3-Clause and bundled dependency notices | AES-CTR and X25519 |
| [Python](https://docs.python.org/3/license.html) | PSF license | Runtime included in Windows builds |
| [PyInstaller](https://pyinstaller.org/en/stable/license.html) | GPL with bootloader distribution exception | Executable packaging |
| [OkHttp](https://square.github.io/okhttp/) | Apache-2.0 | Android source downloads |
| [Bouncy Castle](https://www.bouncycastle.org/about.html) | MIT-style license | Android X25519 and cryptographic primitives |
| [AndroidX](https://developer.android.com/jetpack/androidx) | Apache-2.0 | Android interface and lifecycle |
| [Material Components for Android](https://material.io/components/android) | Apache-2.0 | Android interface widgets |
| [Kotlin and coroutines](https://kotlinlang.org/docs/reference/) | Apache-2.0 | Android implementation |

`src/mtproxy_checker/` is an unmodified vendored copy of upstream commit
`80224c93c47242575107c83eb603d675e49226e8`. The public checker is wrapped by
`src/proxyfinder/probes.py`; that wrapper pins public IP addresses, selects a
transport explicitly and keeps TCP and protocol measurements separate.

The Windows build includes dependency license files under `third_party/` in
the bundle. Source builds use dynamically linked Qt libraries. For rebuilding
with modified LGPL components, follow `scripts/build.ps1` using the desired
compatible dependency build; the project source and build steps are provided.

The icon is an original geometric paper-plane graphic. This application is
independent and is not an official Telegram product.
