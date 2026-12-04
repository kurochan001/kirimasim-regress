# M6e proposal for opening compared waveforms in Surfer

[日本語](m6e-paired-surfer-proposal.ja.md)

The triage plan opens both compared waveforms at the first observed difference. The VCD comparison reports physical time in femtoseconds, and each Surfer connection takes timestamps in the ticks of the loaded waveform. [Triage](../PLAN.md#triage) · [VCD comparison](m6b-wave-diff-proposal.md) · [Surfer viewer](m6c-surfer-view-proposal.md)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `e5515e1`.

## Choices

- Use two existing Surfer instances with distinct WCP ports. Send each file and its own timestamp through WCP. This is the recommendation.
- Launch and manage Surfer processes from the tool. This would require locating the application and deciding when to replace or close windows on each platform.

## Recommended interface

- Add `wave-diff <earlier.vcd> <later.vcd> --view <earlier-port> <later-port>`. Both ports must be valid and distinct. Connect to the two explicit WCP endpoints on `127.0.0.1`.
- Open the two input files and show the same signals that differed at the first observed difference. Use the same physical time on both sides where their native ticks can express it. Label the marker `First observed difference`. If a waveform cannot express that time, open it and report that its viewer could not be positioned exactly.
- When the comparison found no difference, open the two waveforms without positioning them. Add any signals explicitly selected with `--signal`. Keep the comparison output on stdout, including with `--json`. Viewer messages go to stderr. If either viewer fails, try the other and return 1 after printing the comparison.
- Use Surfer 0.7.0. To launch separate viewers, start each in a different directory containing its own `.surfer/config.toml` with `[wcp]`, `autostart = true` and its own `address`. [Surfer directory configuration](https://docs.surfer-project.org/book/configuration/index.html) · [Surfer WCP settings](https://docs.surfer-project.org/book/configuration/config/index.html#wcp)

## Acceptance

- Open two actual VCD waveforms in Surfer 0.7.0 with different time units. Verify each viewer receives its own file, the changed signals, and the cursor, marker and viewport at the same physical time.
- Exercise two small WCP servers in CI. Check no difference, a time that cannot be represented by one viewer, invalid ports and a failed connection with the comparison still available.

## Not confirmed

- Viewer versions other than Surfer 0.7.0. Positioning remains a one-time operation. Each viewer can then be navigated independently.

## Acceptance record

On 2026-12-04 two instances of Surfer 0.7.0 on macOS loaded distinct native Icarus 14.0 development VCD files. At the first observed difference, 5 ns, the earlier file used tick 5 and the later file used tick 5000. Both WCP servers acknowledged positioning requests, and the displayed items in each were the differing bus, its mirror and the `First observed difference` marker.

The automated checks cover exact timestamp conversion, a time unrepresentable in one view, equality without positioning, invalid ports and failure of one endpoint with the other view and JSON comparison still available.
