# TinyASR

- Engine: <https://github.com/dkaraush/tinyasr>, commit `c2e03f26442ab2e4b9e14c3919a85eede2f86d84`, Apache-2.0 (`LICENSE`).
- `models/vi.tzf.gz`, `models/silero_vad.onnx.gz`: copied from `models/` of that commit. TinyASR models are Apache-2.0, trained
  mainly on [YODAS v3](https://huggingface.co/datasets/espnet/yodas3) (CC BY 3.0). Silero VAD is MIT (`LICENSE-SILERO`).
- `lib/`: that commit, built without changes and stripped:

```bash
cargo rustc --release --features c-api --crate-type cdylib   # libtinyasr.so -> lib/linux-x86_64.so
CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc \
  cargo rustc --release --features c-api --crate-type cdylib --target x86_64-pc-windows-gnu   # tinyasr.dll -> lib/windows-amd64.dll
```

A library for another system goes in `lib/` as `<system>-<machine>`, lower case, as Python's `platform` names them
(`darwin-arm64.dylib`).
