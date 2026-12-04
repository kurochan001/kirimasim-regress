# M6f proposal for comparing saved FST waveforms

[日本語](m6f-fst-comparison-proposal.ja.md)

The triage plan compares saved waveforms to locate the first observed difference. Several simulators can write FST, and Surfer can open the original files. [Triage](../PLAN.md#triage) · [Surfer command line](https://docs.surfer-project.org/book/#starting-surfer)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `47f4ba4`.

## Choices

- Implement a binary FST reader in Python. The tool would need to maintain the format and compression handling.
- Use GTKWave's optional `fst2vcd` command and apply the current digital VCD comparison to its output. This is the recommendation. [fst2vcd manual](https://gtkwave.github.io/gtkwave/man/fst2vcd.1.html)

## Recommended interface

- `wave-diff <earlier> <later>` accepts FST files alongside VCD files. When a path ends in `.fst`, use `fst2vcd` on `PATH`. `--fst2vcd <command>` selects another executable. Compare only after FST conversion succeeds, using a temporary file for the converted stream.
- Keep the original paths in the comparison and send them to Surfer with `--view`. Use the decoder's time scale for FST positions. Continue to report dump gaps and unsupported values using the VCD comparison rules.
- A missing decoder or a failed conversion gives a diagnostic and an error exit. VCD comparison by itself uses no external decoder.

## Acceptance

- Compare actual Icarus FST files with a change, with a dump gap, and against an original VCD. Compare a Verilator FST file with the same expected value change. Open a compared FST pair in Surfer and check the first difference marker.
- Exercise the converter interface, failure handling and mixed input formats with a small stand-in so CI does not need GTKWave.

## Not confirmed

- Non-digital values. Conversion takes temporary disk space proportional to the expanded VCD. Comparisons use the time and declarations emitted by the installed decoder.

## Acceptance record

On 2026-12-04 the `fst2vcd` binary from GTKWave 3.3.116 on Ubuntu 24.04 decoded actual FST from Icarus Verilog 14.0 devel and Verilator 5.054. A change to `tb.bus` and `tb.mirror` was first observed at 5 ns. An Icarus FST with a dump gap gave incomplete evidence through 10 ns. The original Icarus VCD and FST agreed over the same extent.

Two Surfer 0.7.0 viewers on macOS opened the original Icarus FST files. Each displayed the bus, mirror and first difference marker, and acknowledged positioning at 5 ns. The automated checks cover mixed formats, native time scales, absent decoders and rejecting partial output after a decoder failure. The JSON output includes both effective time scales in `timescales_fs`.

### kirimasim FST

On 2026-12-04, kirimasim `90d23767` on macOS wrote two native FST files with `--wave=<file>.fst` from a small digital design. The design resolved values to 1 ps and had one changed value at 5 ns on a four-bit bus and its mirror. GTKWave 3.3.116 decoded the files, and `wave-diff` reported both signal differences at 5 ns. The earlier FST agreed with the VCD that kirimasim wrote for the same design through the last recorded time at 10 ns. Two Surfer 0.7.0 viewers opened the original FST files and each displayed both signals and the marker at 5 ns.
