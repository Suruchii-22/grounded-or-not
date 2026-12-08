Browser runtime from the official [Pyodide 314.0.8 distribution](https://github.com/pyodide/pyodide/tree/314.0.8). The live demo serves the runtime alongside the Python checker.

`pyodide.asm.wasm.gz` contains the original `pyodide.asm.wasm` compressed with gzip. In `pyodide.js`, the `getInstantiateWasmFunc` loader reads the compressed file and streams it through `DecompressionStream` before instantiating WebAssembly. GitHub Pages can serve this compressed file without custom response headers.
