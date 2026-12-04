# M6b proposal for comparing saved VCD waveforms

[日本語](m6b-wave-diff-proposal.ja.md)

The triage plan compares two saved waveforms to find the first time with different signal values. This step uses VCD files. Icarus Verilog and Verilator can generate VCD. [Icarus VCD output](https://steveicarus.github.io/iverilog/usage/vvp_flags.html) · [Verilator trace documentation](https://verilator.org/guide/latest/faq.html)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `0a42552`.

## Choices

- Compare the text lines or timestamps in the files. File-local identifiers, scale, formatting and changes within a time slot could give a difference that is absent from the observed waveforms.
- Compare settled values by hierarchical signal name and physical time. Stream the waveform changes. This is the recommendation.

## Recommended interface

- `wave-diff <earlier.vcd> <later.vcd> [--signal <path>] [--json]` reads two traces. The JSON schema is `kirimasim-regress.wave-diff/1`. The default compares matching supported signal declarations. Use repeated `--signal` for an explicit selection when the files also contain different signals. A selected signal must exist on both sides with the same width and kind of data.
- Compare four-state scalar and vector values at the ends of time slots, with time converted to integer femtoseconds. Resolve file-local identifiers and aliases from the declarations. Keep X and Z as values. The first observed difference gives its time and the signals and values that differ there.
- Compare over the recorded overlap. Report time ranges or signals without values on both sides as incomplete evidence. Treat a dump-off interval as missing observations. Ignore differences in declaration order, identifier allocation and redundant value changes. Unsupported value types and different trace lengths must remain visible in the result.
- Use the result to locate the next inspection. The command reads files and prints evidence. Opening them in Surfer and comparing kirimasim state digests are separate steps.

## Acceptance

- Generate two actual Icarus Verilog dumps and confirm the expected first differing tick. Compare equivalent traces with distinct time scales, identifier codes and declaration orders.
- Check simultaneous signal changes, padded vectors, alias names, dump-off gaps, traces with unequal ends, selected width mismatches and malformed files.

## Not confirmed

- FST, real and string values, and difference within one simulation time slot. Use a separate format or simulator state data when those observations are needed.
